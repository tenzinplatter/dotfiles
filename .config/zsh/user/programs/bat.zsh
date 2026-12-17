if command -v "bat" &>/dev/null; then
    #! alias -g -- h='-h 2>&1 | bat --language=help --style=plain --paging=never --color always' # <--- this is discouraged! This conflicts with posix -h test operator
    alias -g -- --help='--help 2>&1 | bat --language=help --style=plain --paging=never --color always'
    alias cat='bat'
    function catf() {
      local filename="$1"
      if [[ ! -f "$filename" ]]; then
        echo "Error: File '$filename' does not exist."
        return 1
      fi
      local extension="${filename##*.}"
      tail -f "$filename" | bat -l "$extension" --paging=never
    }
fi
