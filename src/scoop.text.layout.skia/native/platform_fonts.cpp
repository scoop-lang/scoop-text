// Short-lived system font discovery. All native faces and file streams are
// released before the immutable Scoop pack is returned to its caller.
#if defined(_WIN32) && !defined(NOMINMAX)
#define NOMINMAX
#endif
#include "include/core/SkData.h"
#include "include/core/SkFontArguments.h"
#include "include/core/SkFontMgr.h"
#include "include/core/SkStream.h"
#include "include/core/SkTypeface.h"
#include "src/core/SkUTF.h"
#if defined(__APPLE__)
#include "include/ports/SkFontMgr_mac_ct.h"
#elif defined(_WIN32)
#include "include/ports/SkTypeface_win.h"
#elif defined(__ANDROID__)
#include "include/core/SkFontScanner.h"
#include "include/ports/SkFontMgr_android.h"
#include "include/ports/SkFontMgr_android_ndk.h"
#include "include/ports/SkFontScanner_FreeType.h"
#elif defined(__OHOS__)
#include "include/ports/SkFontMgr_directory.h"
#include <dlfcn.h>
#include <native_drawing/drawing_text_typography.h>
#elif defined(__linux__) && !defined(__wasm__)
#include "include/ports/SkFontMgr_fontconfig.h"
#include "include/ports/SkFontScanner_FreeType.h"
#endif
#include <algorithm>
#include <climits>
#include <memory>
#include <string>
#include <vector>

namespace {
using Manager = sk_sp<SkFontMgr>;
using Face = sk_sp<SkTypeface>;
using Coordinate = SkFontArguments::VariationPosition::Coordinate;

std::vector<Manager> systemManagers() {
  std::vector<Manager> out;
#if defined(__APPLE__)
  out.push_back(SkFontMgr_New_CoreText(nullptr));
#elif defined(_WIN32)
  out.push_back(SkFontMgr_New_DirectWrite());
#elif defined(__ANDROID__)
  auto fonts = SkFontMgr_New_AndroidNDK(false, SkFontScanner_Make_FreeType());
  // Shell processes may not have access to the application font service.
  if (!fonts || fonts->countFamilies() == 0)
    fonts = SkFontMgr_New_Android(nullptr, SkFontScanner_Make_FreeType());
  out.push_back(std::move(fonts));
#elif defined(__OHOS__)
  // Native Drawing is available to UIAbility hosts, but its Ark runtime
  // dependencies can be absent in standalone native processes. Don't make
  // even explicit-font consumers load that runtime at process startup.
  std::unique_ptr<void, decltype(&dlclose)> drawing(
      dlopen("libnative_drawing.so", RTLD_NOW | RTLD_LOCAL), dlclose);
  if (drawing) {
    auto get = reinterpret_cast<decltype(&OH_Drawing_GetSystemFontConfigInfo)>(
        dlsym(drawing.get(), "OH_Drawing_GetSystemFontConfigInfo"));
    auto drop = reinterpret_cast<decltype(&OH_Drawing_DestroySystemFontConfigInfo)>(
        dlsym(drawing.get(), "OH_Drawing_DestroySystemFontConfigInfo"));
    if (get && drop) {
      OH_Drawing_FontConfigInfoErrorCode error;
      std::unique_ptr<OH_Drawing_FontConfigInfo, decltype(drop)> config(
          get(&error), drop);
      if (config)
        for (size_t i = 0; i < config->fontDirSize; ++i)
          out.push_back(SkFontMgr_New_Custom_Directory(config->fontDirSet[i]));
    }
  }
  if (out.empty())
    out.push_back(SkFontMgr_New_Custom_Directory("/system/fonts"));
#elif defined(__linux__) && !defined(__wasm__)
  out.push_back(
      SkFontMgr_New_FontConfig(nullptr, SkFontScanner_Make_FreeType()));
#endif
  out.erase(std::remove(out.begin(), out.end(), nullptr), out.end());
  return out;
}

// The caller's alias remains stable. Keep the actual family separately so
// diagnostics and exports never claim that a substitute was the original.
Face primary(const Manager &manager, const std::string &family,
             SkFontStyle style) {
  const char *name = family.c_str();
#if defined(__APPLE__)
  if (family == "sans-serif")
    name = "Helvetica";
  if (family == "serif")
    name = "Times";
  if (family == "monospace")
    name = "Menlo";
#elif defined(_WIN32)
  if (family == "sans-serif")
    name = "Segoe UI";
  if (family == "serif")
    name = "Times New Roman";
  if (family == "monospace")
    name = "Consolas";
#elif defined(__OHOS__)
  // A directory manager has no generic-family map. Its first face may
  // even be an emoji font. Prefer the OS text family when installed.
  if (family == "sans-serif" || family == "system-ui") {
    auto face = manager->matchFamilyStyle("HarmonyOS Sans", style);
    if (face)
      return face;
  }
#endif
  if (family != "system-ui") {
    auto face = manager->matchFamilyStyle(name, style);
    if (face)
      return face;
  }
  if (family == "sans-serif" || family == "system-ui")
    return manager->legacyMakeTypeface(nullptr, style);
  return nullptr;
}

bool visible(SkUnichar c) {
  if (c == 9 || c == 10 || c == 13 || c == 0x85 || c == 0xad || c == 0x2060 ||
      c == 0xfeff || (c >= 0x200b && c <= 0x200f) ||
      (c >= 0x2028 && c <= 0x202e) || (c >= 0x2066 && c <= 0x2069) ||
      (c >= 0xfe00 && c <= 0xfe0f) || (c >= 0xe0100 && c <= 0xe01ef))
    return false;
  return true;
}

bool covers(const Face &face, const std::vector<SkUnichar> &units) {
  if (!face)
    return false;
  for (auto cp : units)
    if (!face->unicharToGlyph(cp))
      return false;
  return true;
}

bool design(const Face &face, int &index, std::vector<Coordinate> &coords) {
  const int count = face->getVariationDesignPosition({});
  const int expected = face->getVariationDesignParameters({});
  if (expected > 0 && count != expected)
    return false;
#if defined(__OHOS__)
  // FreeType encodes a named instance in bits 16..30 of face_index.
  // Recreate it from its coordinates and the low 16-bit collection index.
  if (index > 0xffff) {
    if (count <= 0)
      return false;
    index &= 0xffff;
  }
#endif
  coords.resize(std::max(0, count));
  return count <= 0 ||
         face->getVariationDesignPosition({coords.data(), coords.size()}) == count;
}

struct Selection {
  Face face;
  std::string alias;
  SkString resolved;
  bool fallback;
  sk_sp<SkData> verified;
};

struct Catalog {
  std::vector<Manager> managers = systemManagers();
  std::vector<Selection> faces;
  std::vector<size_t> active;
  SkFontStyle style;
  std::string language;
  std::string issue;
  std::unique_ptr<SkStreamAsset> stream;
  std::vector<Coordinate> axes;
  char tag[4];

  // An installed face can be usable by the OS but not reproducible
  // from its exported stream. Reject it before deciding fallback coverage.
  bool add(Face face, const std::string &alias, bool fallback) {
    for (size_t i = 0; i < faces.size(); ++i) {
      auto &known = faces[i];
      if (known.alias == alias && known.face->uniqueID() == face->uniqueID()) {
        if (!fallback)
          known.fallback = false;
        active.push_back(i);
        return true;
      }
    }
    SkString family;
    face->getFamilyName(&family);
    // CoreText can report a generic .LastResort box for every Unicode scalar.
    // It is not coverage and must not turn a strict missing-glyph error into
    // success.
    if (family.equals(".LastResort") || family.equals("LastResort"))
      return false;
    if (family.isEmpty() || face->isSyntheticBold() ||
        face->isSyntheticOblique())
      return false;
    sk_sp<SkData> verified;
#if defined(__OHOS__)
    // Reject a broken directory face before it can block another family or
    // claim coverage for a grapheme. Reopen the same member and instance.
    int index = 0;
    auto data = face->openStream(&index);
    auto reject = [&](const char *reason) {
      issue = std::string(family.c_str()) + ", collection index " +
              std::to_string(index) + ": " + reason;
      return false;
    };
    if (!data || index < 0 || !data->getLength() || data->getLength() > INT_MAX)
      return reject("invalid font stream");
    if (!design(face, index, axes))
      return reject("invalid variation coordinates");
    SkFontArguments args;
    args.setCollectionIndex(index);
    args.setVariationDesignPosition({axes.data(), static_cast<int>(axes.size())});
    auto copy = managers.front()->makeFromStream(std::move(data), args);
    if (!copy || copy->countGlyphs() != face->countGlyphs())
      return reject("font member cannot be decoded");
#elif defined(__APPLE__)
    int index = 0;
    auto data = face->openStream(&index);
    if (!data || index < 0 || data->getLength() > INT_MAX)
      return false;
    if (index == 0) {
      verified = SkData::MakeFromStream(data.get(), data->getLength());
      if (!verified)
        return false;
      auto copy = managers.front()->makeFromData(verified, 0);
      if (!copy || copy->countGlyphs() != face->countGlyphs())
        return false;
    }
#endif
    active.push_back(faces.size());
    faces.push_back({std::move(face), alias, std::move(family), fallback,
                     std::move(verified)});
    return true;
  }

  // A fallback must cover the entire grapheme. Never combine unrelated
  // faces for the base and its marks, or for individual parts of a ZWJ
  // sequence.
  bool complete(const std::vector<SkUnichar> &units) {
    if (units.empty())
      return true;
    for (size_t i : active)
      if (covers(faces[i].face, units))
        return true;
    // Keep the alias outside the vector that add() can reallocate.
    const auto anchor = faces[active.front()];
    const char *lang = language.c_str();
    for (const auto &manager : managers) {
      for (auto cp : units) {
        auto face = manager->matchFamilyStyleCharacter(anchor.resolved.c_str(),
                                                       style, &lang, 1, cp);
        if (covers(face, units) && add(std::move(face), anchor.alias, true))
          return true;
      }
#if defined(__OHOS__) || defined(__APPLE__)
      // Directory managers have no fallback database. A preferred system
      // fallback may also be unavailable as a reproducible font stream.
      for (int i = 0; i < manager->countFamilies(); ++i) {
        auto set = manager->createStyleSet(i);
        auto face = set ? set->matchStyle(style) : nullptr;
        if (covers(face, units) && add(std::move(face), anchor.alias, true))
          return true;
      }
#endif
    }
    return false;
  }
};

struct Text {
  const char *data;
  int64_t length;
};
struct Metadata {
  Text alias, resolved;
  int64_t length;
  int32_t index, axes, fallback;
};
struct Variation {
  const char *tag;
  double value;
};
} // namespace

extern "C" {
Catalog *scoop_tl_platform_open() {
  try {
    auto result = std::make_unique<Catalog>();
    return result->managers.empty() ? nullptr : result.release();
  } catch (...) {
    return nullptr;
  }
}
void scoop_tl_platform_close(Catalog *c) { delete c; }

Text scoop_tl_platform_issue(Catalog *c) {
  return {c->issue.data(), static_cast<int64_t>(c->issue.size())};
}

int32_t scoop_tl_platform_begin(Catalog *c, int32_t weight, int32_t width,
                                int32_t slant, const char *language,
                                int64_t length) {
  try {
    if (length <= 0 || length > INT_MAX)
      return 0;
    c->active.clear();
    c->issue.clear();
    c->language.assign(language, static_cast<size_t>(length));
    c->style =
        SkFontStyle(weight, width, static_cast<SkFontStyle::Slant>(slant));
    return 1;
  } catch (...) {
    return 0;
  }
}
int32_t scoop_tl_platform_family(Catalog *c, const char *bytes,
                                 int64_t length) {
  try {
    if (length <= 0 || length > INT_MAX)
      return -1;
    std::string name(bytes, static_cast<size_t>(length));
    bool unavailable = false;
    for (const auto &manager : c->managers) {
      auto face = primary(manager, name, c->style);
      if (!face)
        continue;
      if (c->add(std::move(face), name, false))
        return 1;
      unavailable = true;
    }
    return unavailable ? -2 : 0;
  } catch (...) {
    return -1;
  }
}

// Return -1 on success, -2 on failure, or the first unsupported UTF-8 offset.
// Continue collecting other fallback faces when the caller accepts
// placeholders.
int64_t scoop_tl_platform_cover(Catalog *c, const char *text, int64_t length,
                                const int64_t *boundaries, int64_t count,
                                bool strict) {
  try {
    if (c->active.empty() || count < 1 || boundaries[0] != 0 ||
        boundaries[count - 1] != length || length < 0 || length > INT_MAX)
      return -2;
    int64_t first = -1;
    std::vector<SkUnichar> units;
    for (int64_t i = 1; i < count; ++i) {
      const auto start = boundaries[i - 1], end = boundaries[i];
      if (end <= start || end > length)
        return -2;
      units.clear();
      auto cursor = text + start;
      while (cursor < text + end) {
        auto cp = SkUTF::NextUTF8(&cursor, text + end);
        if (cp < 0)
          return -2;
        if (visible(cp))
          units.push_back(cp);
      }
      if (!c->complete(units) && first < 0) {
        first = start;
        if (strict)
          break;
      }
    }
    return first;
  } catch (...) {
    return -2;
  }
}

int64_t scoop_tl_platform_count(Catalog *c) {
  return static_cast<int64_t>(c->faces.size());
}

// Borrow one stream at a time. The caller copies it before moving to the next
// face. Reading the current design position preserves named variable instances.
Metadata scoop_tl_platform_read(Catalog *c, int64_t id) {
  try {
    if (id < 0 || static_cast<size_t>(id) >= c->faces.size())
      return {};
    auto &entry = c->faces[id];
    const auto &face = entry.face;
    int index = 0;
    if (entry.verified)
      c->stream = std::make_unique<SkMemoryStream>(std::move(entry.verified));
    else
      c->stream = face->openStream(&index);
    if (!c->stream || index < 0)
      return {};
    const size_t size = c->stream->getLength();
    if (!size || size > INT_MAX)
      return {};
    if (!design(face, index, c->axes))
      return {};
    return {
        {entry.alias.data(), static_cast<int64_t>(entry.alias.size())},
        {entry.resolved.c_str(), static_cast<int64_t>(entry.resolved.size())},
        static_cast<int64_t>(size),
        index,
        static_cast<int32_t>(c->axes.size()),
        entry.fallback ? 1 : 0};
  } catch (...) {
    return {};
  }
}
Variation scoop_tl_platform_axis(Catalog *c, int32_t index) {
  if (index < 0 || static_cast<size_t>(index) >= c->axes.size())
    return {};
  const auto &coordinate = c->axes[index];
  for (int byte = 0; byte < 4; ++byte)
    c->tag[byte] =
        static_cast<char>((coordinate.axis >> (24 - 8 * byte)) & 255);
  return {c->tag, coordinate.value};
}
int32_t scoop_tl_platform_copy(Catalog *c, void *output, int64_t length) {
  try {
    if (!c->stream || length <= 0 || length > INT_MAX ||
        static_cast<size_t>(length) != c->stream->getLength())
      return 0;
    const auto actual = c->stream->read(output, static_cast<size_t>(length));
    c->stream.reset();
    return actual == static_cast<size_t>(length) ? 1 : 0;
  } catch (...) {
    return 0;
  }
}
}
