on run args
    set srcFile to item 1 of args
    set destFile to item 2 of args
    set expectedName to item 3 of args
    set inputRef to POSIX file srcFile as alias
    with timeout of 900 seconds
        tell application "Microsoft Word"
            if exists document expectedName then error "Refusing to reuse an open document"
            open inputRef read only true add to recent files false
            set probe to document expectedName
            try
                if name of probe is not expectedName then error "Different document"
                repaginate probe
                save as probe file name destFile file format format PDF add to recent files false
                close probe saving no
                return version
            on error msg number n
                try
                    close document expectedName saving no
                end try
                error msg number n
            end try
        end tell
    end timeout
end run
