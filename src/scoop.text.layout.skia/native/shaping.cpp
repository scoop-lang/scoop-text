// The context belongs to one Scoop engine or renderer. No borrowed array or
// canvas survives an entry point, and no C++ exception crosses the ABI.
#if defined(_WIN32) && !defined(NOMINMAX)
#define NOMINMAX
#endif
#include "include/core/SkCanvas.h"
#include "include/core/SkData.h"
#include "include/core/SkFont.h"
#include "include/core/SkFontArguments.h"
#include "include/core/SkFontMgr.h"
#include "include/core/SkPaint.h"
#include "include/core/SkBlurTypes.h"
#include "include/core/SkMaskFilter.h"
#include "include/core/SkPath.h"
#include "include/core/SkStream.h"
#include "include/core/SkTextBlob.h"
#include "include/core/SkTypeface.h"
#include "src/core/SkUTF.h"
#include "third_party/externals/harfbuzz/src/hb.h"
#include "third_party/externals/harfbuzz/src/hb-ot.h"

#if defined(__APPLE__)
#include "include/ports/SkFontMgr_mac_ct.h"
#elif defined(_WIN32)
#include "include/ports/SkTypeface_win.h"
#elif defined(__wasm__)
#include "include/ports/SkFontMgr_empty.h"
#else
#include "include/ports/SkFontScanner_FreeType.h"
#endif

#include <algorithm>
#include <climits>
#include <cmath>
#include <cstring>
#include <memory>
#include <vector>

namespace {
using Blob = std::unique_ptr<hb_blob_t, decltype(&hb_blob_destroy)>;
using Face = std::unique_ptr<hb_face_t, decltype(&hb_face_destroy)>;
using Font = std::unique_ptr<hb_font_t, decltype(&hb_font_destroy)>;
using Buffer = std::unique_ptr<hb_buffer_t, decltype(&hb_buffer_destroy)>;

// Shape modes shared with appendRun. Drawing receives already placed glyphs.
enum ShapeMode : int32_t { HorizontalLtr, HorizontalRtl, Upright, SidewaysLtr, SidewaysRtl };

hb_direction_t bufferDirection(ShapeMode mode) {
  if (mode == Upright) return HB_DIRECTION_TTB;
  return mode == HorizontalRtl || mode == SidewaysRtl ? HB_DIRECTION_RTL : HB_DIRECTION_LTR;
}

struct Entry {
  sk_sp<SkData> data;
  sk_sp<SkTypeface> base;
  Face face;
  Font font;
};
struct Glyph {
  int64_t cluster;
  double x, y, advance;
  double left, top, width, height;
  int32_t id, boundaryFlags;
};
struct FaceInfo {
  int32_t weight, width, slant;
};
struct LineMetrics {
  double ascent, descent, ideographicOffset;
  int32_t hasIdeographic;
};
struct Color {
  double red, green, blue, alpha;
};
struct Context {
  std::vector<Entry> entries;
  std::vector<hb_variation_t> axes;
  std::vector<hb_feature_t> features;
  std::vector<Glyph> glyphs;
  std::vector<SkPoint> points;
  std::vector<SkGlyphID> ids;
  sk_sp<SkTypeface> current;
  double size = 0;
  int64_t selected = -1;
  double factor = 0;
  bool bold = false;
  bool oblique = false;
};

// The extra flag is private to the bridge. HarfBuzz's unsafe flags remain intact.
constexpr int32_t stableInterior = 4;

// Font table fields are big-endian and can be unaligned. Callers check each
// complete fixed header, then bound variable-length arrays by the enclosing table.
uint16_t u16(const char* p) {
  const auto* b = reinterpret_cast<const unsigned char*>(p);
  return static_cast<uint16_t>((b[0] << 8) | b[1]);
}
uint32_t u32(const char* p) {
  return (static_cast<uint32_t>(u16(p)) << 16) | u16(p + 2);
}

// Only accept a format-6 sparse class lookup where every glyph in the run
// misses. Start-state entries for all four reserved classes (including end of
// text and out-of-bounds) must be no-ops returning to state zero.
bool inertLigatures(const char* data, unsigned size, const hb_set_t* used) {
  if (size < 28) return false;
  const auto classes = u32(data), lookup = u32(data + 4);
  const auto states = u32(data + 8), entries = u32(data + 12);
  if (lookup < 28 || states < lookup || states - lookup < 12 || entries < states ||
      entries > size || size - entries < 6 || classes < 4 ||
      classes > (entries - states) / 2) return false;
  if (u32(data + states) || u32(data + states + 4) || u32(data + entries)) return false;
  const auto* table = data + lookup;
  if (u16(table) != 6 || u16(table + 2) != 4) return false;
  const unsigned count = u16(table + 4);
  if (count > (states - lookup - 12) / 4) return false;
  for (unsigned i = 0; i < count; ++i)
    if (hb_set_has(used, u16(table + 12 + 4 * i))) return false;
  return true;
}

// AAT fonts can contain both kern and morx. A successful unkerned probe alone
// cannot establish how a state machine behaves on shorter slices. Only accept
// a single v2 chain of inert ligatures and an optional final per-glyph mapping.
// Check even disabled subtables so the proof never depends on feature selection.
bool independentSubstitution(hb_font_t* font, const char* text,
                             const hb_glyph_info_t* info, unsigned count) {
  Blob morx(hb_face_reference_table(hb_font_get_face(font), HB_TAG('m','o','r','x')),
            hb_blob_destroy);
  unsigned size = 0;
  const auto* bytes = hb_blob_get_data(morx.get(), &size);
  if (!size) return true;
  if (size < 24 || u32(bytes) != 0x00020000 || u32(bytes + 4) != 1 ||
      u32(bytes + 12) != size - 8) return false;
  const auto features = u32(bytes + 16), tables = u32(bytes + 20);
  if (features > (size - 24) / 12) return false;
  std::unique_ptr<hb_set_t, decltype(&hb_set_destroy)> used(hb_set_create(), hb_set_destroy);
  for (unsigned i = 0; i < count; ++i) {
    hb_codepoint_t glyph;
    if (!hb_font_get_nominal_glyph(font, text[i], &glyph) || glyph != info[i].codepoint)
      return false;
    hb_set_add(used.get(), glyph);
  }
  if (!hb_set_allocation_successful(used.get())) return false;
  unsigned offset = 24 + features * 12;
  for (unsigned i = 0; i < tables; ++i) {
    if (size - offset < 12) return false;
    const auto* sub = bytes + offset;
    const auto length = u32(sub), coverage = u32(sub + 4);
    if (length < 12 || length > size - offset) return false;
    if (coverage == 0x20000004 && i + 1 == tables) return true;
    if (coverage != 0x20000002 || !inertLigatures(sub + 12, length - 12, used.get()))
      return false;
    offset += length;
  }
  return true;
}

// A single horizontal format-0 kern table adjusts adjacent pairs only. Reject
// other positioning mechanisms, contextual tables and fonts with mark classes.
bool simplePairs(hb_face_t* face) {
  for (const auto tag : {HB_TAG('G','P','O','S'), HB_TAG('G','D','E','F'),
                         HB_TAG('k','e','r','x'), HB_TAG('t','r','a','k'),
                         HB_TAG('G','S','U','B'), HB_TAG('m','o','r','t'),
                         HB_TAG('S','i','l','f')}) {
    Blob table(hb_face_reference_table(face, tag), hb_blob_destroy);
    if (hb_blob_get_length(table.get())) return false;
  }
  Blob kern(hb_face_reference_table(face, HB_TAG('k','e','r','n')), hb_blob_destroy);
  unsigned length = 0;
  const auto* bytes = hb_blob_get_data(kern.get(), &length);
  // Apple v1 uses 32-bit version, count and length. Microsoft v0 uses 16-bit
  // fields and an extra subtable version. Read only the fixed-size headers.
  return (length >= 24 && u32(bytes) == 0x00010000 && u32(bytes + 4) == 1 &&
          u32(bytes + 8) == length - 8 && u32(bytes + 12) == 0) ||
         (length >= 18 && u32(bytes) == 1 && u16(bytes + 4) == 0 &&
          u16(bytes + 6) == length - 4 && u16(bytes + 8) == 1);
}

// In e.g. Helvetica every "11" is kerned. No pair is safe to cut, yet all
// interior advances survive a line break. Certify that the entire simple run
// is independently breakable before kerning, using the same face and script.
// This extra linear pass is restricted to runs with consecutive unsafe edges.
bool pairAdjustmentsOnly(hb_font_t* font, hb_buffer_t* shaped, const char* text, int length,
                         const hb_glyph_info_t* info, unsigned count) {
  if (length < 16 || count != static_cast<unsigned>(length)) return false;
  const bool digits = text[0] >= '0' && text[0] <= '9';
  unsigned unsafe = 0;
  bool chain = false;
  for (unsigned i = 0; i < count; ++i) {
    const auto ch = text[i];
    const bool letter = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z');
    if (digits ? (ch < '0' || ch > '9') : !letter) return false;
    if (info[i].cluster != i || !info[i].codepoint) return false;
    if (hb_glyph_info_get_glyph_flags(info + i) & HB_GLYPH_FLAG_UNSAFE_TO_BREAK) ++unsafe;
    else unsafe = 0;
    if (unsafe >= 3) chain = true;
  }
  if (!chain || !simplePairs(hb_font_get_face(font)) ||
      !independentSubstitution(font, text, info, count)) return false;
  Buffer b(hb_buffer_create(), hb_buffer_destroy);
  auto probe = b.get();
  hb_segment_properties_t props;
  hb_buffer_get_segment_properties(shaped, &props);
  hb_buffer_set_segment_properties(probe, &props);
  hb_buffer_set_flags(probe, hb_buffer_get_flags(shaped));
  hb_buffer_set_cluster_level(probe, hb_buffer_get_cluster_level(shaped));
  hb_buffer_add_utf8(probe, text, length, 0, length);
  const hb_feature_t off = {HB_TAG('k','e','r','n'), 0, 0, HB_FEATURE_GLOBAL_END};
  hb_shape(font, probe, &off, 1);
  unsigned n = 0;
  const auto* plain = hb_buffer_get_glyph_infos(probe, &n);
  if (!hb_buffer_allocation_successful(probe) || n != count) return false;
  for (unsigned i = 0; i < count; ++i) {
    if (plain[i].cluster != i || plain[i].codepoint != info[i].codepoint ||
        (hb_glyph_info_get_glyph_flags(plain + i) & HB_GLYPH_FLAG_UNSAFE_TO_BREAK)) return false;
  }
  return true;
}

sk_sp<SkTypeface> decode(sk_sp<SkData> data, int index, hb_face_t* face) {
#if defined(__APPLE__)
  // CoreText's data manager ignores non-zero collection indices. Repack
  // the requested face alone, omitting a now-invalid collection signature.
  if (index != 0) {
    Face single(hb_face_builder_create(), hb_face_destroy);
    unsigned count = hb_face_get_table_tags(face, 0, nullptr, nullptr);
    std::vector<hb_tag_t> tags(count);
    hb_face_get_table_tags(face, 0, &count, tags.data());
    for (auto tag : tags) {
      if (tag == HB_TAG('D','S','I','G')) continue;
      Blob table(hb_face_reference_table(face, tag), hb_blob_destroy);
      if (!hb_face_builder_add_table(single.get(), tag, table.get())) return {};
    }
    Blob blob(hb_face_reference_blob(single.get()), hb_blob_destroy);
    unsigned length = 0;
    auto bytes = hb_blob_get_data(blob.get(), &length);
    if (!length) return {};
    data = SkData::MakeWithCopy(bytes, length);
  }
  auto manager = SkFontMgr_New_CoreText(nullptr);
  return manager ? manager->makeFromData(std::move(data), 0) : nullptr;
#elif defined(_WIN32)
  auto manager = SkFontMgr_New_DirectWrite();
  return manager ? manager->makeFromData(std::move(data), index) : nullptr;
#elif defined(__wasm__)
  auto manager = SkFontMgr_New_Custom_Empty();
  return manager ? manager->makeFromData(std::move(data), index) : nullptr;
#else
  // Load exactly the supplied bytes without querying installed font families.
  auto scanner = SkFontScanner_Make_FreeType();
  SkFontArguments args;
  args.setCollectionIndex(index);
  return scanner ? scanner->MakeFromStream(
      std::make_unique<SkMemoryStream>(std::move(data)), args) : nullptr;
#endif
}

} // namespace

extern "C" {
Context* scoop_tl_new() {
  try {
    return new Context();
  } catch (...) { return nullptr; }
}
void scoop_tl_drop(Context* c) { delete c; }

// A template never shapes or draws. Only immutable snapshots have shared
// ownership. A new font gets its own scale, variations and synthesis settings.
Context* scoop_tl_fork(const Context* source) {
  try {
    auto result = std::make_unique<Context>();
    result->entries.reserve(source->entries.size());
    for (const auto& entry : source->entries) {
      Face face(hb_face_reference(entry.face.get()), hb_face_destroy);
      Font font(hb_font_create(face.get()), hb_font_destroy);
      if (font.get() == hb_font_get_empty()) return nullptr;
      hb_ot_font_set_funcs(font.get());
      result->entries.push_back({entry.data, entry.base, std::move(face), std::move(font)});
    }
    return result.release();
  } catch (...) { return nullptr; }
}
int32_t scoop_tl_add(Context* c, const char* bytes, int64_t length, int32_t index) {
  try {
    if (length <= 0 || length > INT_MAX || index < 0) return -1;
    auto data = SkData::MakeWithCopy(bytes, static_cast<size_t>(length));
    if (!data) return 0;
    Blob blob(hb_blob_create(static_cast<const char*>(data->data()),
                             static_cast<unsigned>(length),
                             HB_MEMORY_MODE_READONLY, nullptr, nullptr), hb_blob_destroy);
    if (static_cast<unsigned>(index) >= hb_face_count(blob.get())) return -1;
    Face face(hb_face_create(blob.get(), index), hb_face_destroy);
    if (!hb_face_get_glyph_count(face.get())) return -1;
    hb_face_make_immutable(face.get());
    auto base = decode(data, index, face.get());
    if (!base) return -1;
    Font font(hb_font_create(face.get()), hb_font_destroy);
    hb_ot_font_set_funcs(font.get());
    c->entries.push_back({std::move(data), std::move(base), std::move(face), std::move(font)});
    return 1;
  } catch (...) { return 0; }
}
FaceInfo scoop_tl_info(Context* c, int64_t index) {
  auto style = c->entries[index].base->fontStyle();
  return {style.weight(), style.width(), static_cast<int32_t>(style.slant())};
}
int32_t scoop_tl_covers(Context* c, int64_t index, const char* bytes, int64_t length) {
  const auto end = bytes + length;
  auto font = c->entries[index].font.get();
  while (bytes < end) {
    auto cp = SkUTF::NextUTF8(&bytes, end);
    if (cp < 0) return 0;
    if (cp == 0x200d || cp == 0x200c || (cp >= 0xfe00 && cp <= 0xfe0f) ||
        (cp >= 0xe0100 && cp <= 0xe01ef)) continue;
    hb_codepoint_t glyph;
    if (!hb_font_get_nominal_glyph(font, cp, &glyph) || !glyph) return 0;
  }
  return 1;
}
void scoop_tl_begin(Context* c) {
  c->axes.clear();
  c->features.clear();
  c->points.clear();
  c->ids.clear();
}
int32_t scoop_tl_option(Context* c, const char* bytes, double value, bool axis) {
  try {
    auto tag = hb_tag_from_string(bytes, 4);
    if (axis) c->axes.push_back({tag, static_cast<float>(value)});
    else c->features.push_back({tag,static_cast<uint32_t>(value),0,HB_FEATURE_GLOBAL_END});
    return 1;
  } catch (...) { return 0; }
}
int32_t scoop_tl_select(Context* c, int64_t index, double size, bool bold, bool oblique) {
  try {
    if (index < 0 || static_cast<size_t>(index) >= c->entries.size() || size <= 0 ||
        !std::isfinite(static_cast<float>(size))) return -1;
    auto& entry = c->entries[index];
    if (c->axes.empty()) c->current = entry.base;
    else {
      std::vector<SkFontArguments::VariationPosition::Coordinate> coords;
      for (auto axis : c->axes) {
        hb_ot_var_axis_info_t info;
        if (!hb_ot_var_find_axis_info(entry.face.get(), axis.tag, &info) ||
            axis.value < info.min_value || axis.value > info.max_value) return -1;
        coords.push_back({axis.tag,axis.value});
      }
      SkFontArguments args;
      args.setVariationDesignPosition({coords.data(),static_cast<int>(coords.size())});
      c->current = entry.base->makeClone(args);
      if (!c->current) return -1;
    }
    const auto upem = hb_face_get_upem(entry.face.get());
    if (!upem || upem > 65536) return -1;
    const int scale = static_cast<int>(upem) * 32;
    hb_font_set_scale(entry.font.get(), scale, scale);
    hb_font_set_variations(entry.font.get(), c->axes.data(), static_cast<unsigned>(c->axes.size()));
    // Reused faces must reset both synthetic parameters even on the normal path.
    const float strength = bold ? 1.0f / 24.0f : 0.0f;
    hb_font_set_synthetic_bold(entry.font.get(), strength, strength, true);
    hb_font_set_synthetic_slant(entry.font.get(), oblique ? 0.25f : 0.0f);
    c->bold = bold;
    c->oblique = oblique;
    c->size = size;
    c->factor = size / scale;
    c->selected = index;
    return 1;
  } catch (...) { return 0; }
}
LineMetrics scoop_tl_metrics(Context* c, bool vertical) {
  const auto font = c->entries[c->selected].font.get();
  hb_font_extents_t extents = {};
  const bool measured = vertical ? hb_font_get_v_extents(font, &extents)
                                 : hb_font_get_h_extents(font, &extents);
  const double above = (vertical ? 0.5 : 0.8) * c->size;
  LineMetrics result = {above, c->size - above, 0.0, 0};
  if (measured && extents.ascender > extents.descender) {
    result.ascent = std::max(0.0, extents.ascender * c->factor);
    result.descent = std::max(0.0, -static_cast<double>(extents.descender) * c->factor);
  }
  // Require a pair from the same BASE script. Synthetic fallback in the
  // layout core is explicit and carries a diagnostic for the affected object.
  const auto direction = vertical ? HB_DIRECTION_TTB : HB_DIRECTION_LTR;
  for (auto script : {HB_TAG('h','a','n','i'), HB_OT_TAG_DEFAULT_SCRIPT}) {
    hb_position_t roman = 0, ideographic = 0;
    if (hb_ot_layout_get_baseline(font, HB_OT_LAYOUT_BASELINE_TAG_ROMAN,
            direction, script, HB_OT_TAG_DEFAULT_LANGUAGE, &roman) &&
        hb_ot_layout_get_baseline(font, HB_OT_LAYOUT_BASELINE_TAG_IDEO_EMBOX_BOTTOM_OR_LEFT,
            direction, script, HB_OT_TAG_DEFAULT_LANGUAGE, &ideographic)) {
      result.ideographicOffset = (static_cast<double>(roman) - ideographic) * c->factor;
      result.hasIdeographic = 1;
      break;
    }
  }
  return result;
}
int64_t scoop_tl_shape(Context* c, const char* text, int64_t length, int64_t start, int64_t end,
                       const char* language, int64_t langSize, int32_t script, ShapeMode mode) {
  try {
    if (length > INT_MAX || langSize > INT_MAX || start < 0 || end <= start || end > length)
      return -1;
    Buffer b(hb_buffer_create(), hb_buffer_destroy);
    auto buffer = b.get();
    auto font = c->entries[c->selected].font.get();
    // Incremental shaping needs the stricter boundary guarantee as well as line safety.
    hb_buffer_set_flags(buffer, HB_BUFFER_FLAG_PRODUCE_UNSAFE_TO_CONCAT);
    hb_buffer_set_cluster_level(buffer, HB_BUFFER_CLUSTER_LEVEL_MONOTONE_GRAPHEMES);
    hb_buffer_add_utf8(buffer,text,static_cast<int>(length),static_cast<unsigned>(start),
                       static_cast<int>(end-start));
    hb_buffer_set_direction(buffer,bufferDirection(mode));
    if (script) hb_buffer_set_script(buffer,static_cast<hb_script_t>(script));
    hb_buffer_set_language(buffer,hb_language_from_string(language,static_cast<int>(langSize)));
    hb_buffer_guess_segment_properties(buffer);
    hb_shape(font,buffer,c->features.data(),static_cast<unsigned>(c->features.size()));
    if (!hb_buffer_allocation_successful(buffer)) return -1;
    unsigned n = 0;
    auto info = hb_buffer_get_glyph_infos(buffer,&n);
    auto pos = hb_buffer_get_glyph_positions(buffer,nullptr);
    const bool pairs = mode == HorizontalLtr && start == 0 && end == length &&
        c->features.empty() && pairAdjustmentsOnly(font, buffer, text, static_cast<int>(length),
                                                   info, n);
    c->glyphs.clear();
    c->glyphs.reserve(n);
    double pen = 0;
    const double unit = c->factor;
    for (unsigned i = 0; i < n; ++i) {
      if (!i || info[i].cluster != info[i-1].cluster) pen = 0;
      hb_glyph_extents_t ink = {};
      hb_font_get_glyph_extents(font, info[i].codepoint, &ink);
      const bool vertical = mode == Upright;
      const bool rotated = mode == SidewaysLtr || mode == SidewaysRtl;
      const auto advance = (vertical ? -1.0*pos[i].y_advance : pos[i].x_advance)*unit;
      const double x = pos[i].x_offset*unit;
      const double y = -pos[i].y_offset*unit;
      const double left = ink.x_bearing*unit, top = -ink.y_bearing*unit;
      const double w = ink.width*unit, h = -ink.height*unit;
      c->glyphs.push_back({info[i].cluster,
          vertical ? x : rotated ? -y : pen+x, vertical ? pen+y : rotated ? pen+x : y,
          advance,rotated ? -top-h : left,rotated ? left : top,rotated ? h : w,rotated ? w : h,
          static_cast<int32_t>(info[i].codepoint),
          static_cast<int32_t>(hb_glyph_info_get_glyph_flags(info+i) &
              (HB_GLYPH_FLAG_UNSAFE_TO_BREAK | HB_GLYPH_FLAG_UNSAFE_TO_CONCAT)) |
              (pairs && i > 0 && i + 1 < n ? stableInterior : 0)});
      pen += advance;
    }
    return n;
  } catch (...) { return -1; }
}
// Return one complete GDEF position, or a sentinel if this exact grapheme
// partition is unavailable. Never keep pointers to Scoop arrays between calls.
double scoop_tl_caret(Context* c, int32_t glyph, ShapeMode mode, int64_t i, int64_t expected) {
  if (i < 0 || i >= expected || expected > INT_MAX || glyph < 0) return -1.0;
  auto* font = c->entries[c->selected].font.get();
  const auto direction = bufferDirection(mode);
  hb_position_t position = 0;
  unsigned n = 1;
  const unsigned total = hb_ot_layout_get_ligature_carets(
      font, direction, glyph, static_cast<unsigned>(i), &n, &position);
  if (n != 1 || total != static_cast<unsigned>(expected)) return -1.0;
  return position * c->factor * (mode == Upright ? -1.0 : 1.0);
}

Glyph scoop_tl_glyph(Context* c, int64_t index) { return c->glyphs[index]; }

int32_t scoop_tl_point(Context* c, int32_t id, double x, double y) {
  try {
    if (id < 0 || id > 65535 || !std::isfinite(static_cast<float>(x)) ||
        !std::isfinite(static_cast<float>(y))) return -1;
    c->points.push_back({static_cast<float>(x),static_cast<float>(y)});
    c->ids.push_back(static_cast<SkGlyphID>(id));
    return 1;
  } catch (...) { return 0; }
}
int32_t scoop_tl_draw(Context* c, SkCanvas* canvas, const char* text, int64_t length,
                      double scale, int32_t mode, Color color, double stroke, double blur,
                      bool paths) {
  try {
    if (length <= 0 || length > INT_MAX || c->ids.empty() || c->ids.size() > INT_MAX ||
        !std::isfinite(static_cast<float>(scale))) return -1;
    SkPaint paint;
    paint.setAntiAlias(true);
    paint.setColor4f({static_cast<float>(color.red), static_cast<float>(color.green),
                      static_cast<float>(color.blue),static_cast<float>(color.alpha)});
    SkFont font(c->current,static_cast<float>(c->size));
    font.setSubpixel(true);
    font.setEmbolden(c->bold);
    if (c->oblique) font.setSkewX(-0.25f);
    if (stroke > 0) {
      paint.setStyle(SkPaint::kStroke_Style);
      paint.setStrokeWidth(static_cast<float>(stroke));
      paint.setStrokeJoin(SkPaint::kRound_Join);
    }
    if (blur > 0)
      paint.setMaskFilter(SkMaskFilter::MakeBlur(kNormal_SkBlurStyle, static_cast<float>(blur)));
    font.setHinting(SkFontHinting::kNone);
    const bool rotated = mode == 3;
    if (mode == 0 || rotated) font.setScaleX(static_cast<float>(scale));
    SkAutoCanvasRestore restore(canvas,true);
    if (rotated) canvas->rotate(90.0f);
    if (mode == 2) canvas->scale(1.0f,static_cast<float>(scale));
    // Outlines carry no second text payload into a PDF. This also keeps
    // decorative passes and generated annotations out of extracted text.
    if (paths) {
      for (size_t i = 0; i < c->ids.size(); ++i) {
        auto path = font.getPath(c->ids[i]);
        if (!path) {
          if (!font.getBounds(c->ids[i], nullptr).isEmpty()) return 0;
          continue;
        }
        SkAutoCanvasRestore scoped(canvas,true);
        const auto p = c->points[i];
        if (rotated) canvas->translate(p.y(), -p.x());
        else canvas->translate(p.x(), mode == 2 ? static_cast<float>(p.y()/scale) : p.y());
        canvas->drawPath(*path,paint);
      }
      return 1;
    }
    SkTextBlobBuilder builder;
    auto& b = builder.allocRunTextPos(font, static_cast<int>(c->ids.size()),static_cast<int>(length));
    std::memcpy(b.utf8text,text,static_cast<size_t>(length));
    for (size_t i=0; i<c->ids.size(); ++i) {
      auto pos = c->points[i];
      b.glyphs[i] = c->ids[i];
      b.points()[i] = rotated ? SkPoint{pos.y(),-pos.x()} :
          mode == 2 ? SkPoint{pos.x(),static_cast<float>(pos.y()/scale)} : pos;
      b.clusters[i] = 0;
    }
    auto blob = builder.make();
    if (!blob) return 0;
    canvas->drawTextBlob(blob,0,0,paint);
    return 1;
  } catch (...) { return 0; }
}
} // extern "C"
