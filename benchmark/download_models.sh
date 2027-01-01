#!/usr/bin/env bash
# Downloads the exact pinned files in models.lock and verifies each SHA-256. Safe to re-run: it resumes.
cd "$(dirname "$0")"; fail=0
get(){ out="models/$(basename "$1")/$3"; mkdir -p "$(dirname "$out")"
  [ -f "$out" ] || { curl -sSL --retry 5 -C - "https://huggingface.co/$1/resolve/$2/$3" -o "$out.part" && mv "$out.part" "$out"; }
  h=$(sha256sum "$out" | cut -d' ' -f1); [ "$h" = "$4" ] && echo "OK $(date -Is) $out" || { echo "BAD CHECKSUM $out $h"; return 1; }; }
n=0; pids=(); while read -r r c f s; do get "$r" "$c" "$f" "$s" & pids+=($!); n=$((n+1)); if [ $((n%3)) = 0 ]; then for p in "${pids[@]}"; do wait $p || fail=1; done; pids=(); fi; done < models.lock
for p in "${pids[@]}"; do wait $p || fail=1; done; exit $fail
