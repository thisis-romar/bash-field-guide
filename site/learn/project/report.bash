#!/usr/bin/env bash
# Count successful events in tab-separated service, status, message records.
set -u -o pipefail

usage() {
    printf '%s\n' 'Usage: bash report.bash [-j workers] -o report.tsv -- input.tsv [input.tsv ...]'
}

fail() {
    printf 'report: %s\n' "$*" >&2
    exit 1
}

jobs=1
output=
while getopts ':hj:o:' opt; do
    case $opt in
        h) usage; exit 0 ;;
        j) jobs=$OPTARG ;;
        o) output=$OPTARG ;;
        *) usage >&2; exit 2 ;;
    esac
done
shift "$((OPTIND - 1))"

if [[ -z $output || $# == 0 || ! $jobs =~ ^[0-9]{1,3}$ ]]; then
    usage >&2
    exit 2
fi
jobs=$((10#$jobs))
if ((jobs < 1 || jobs > 32)); then
    printf 'report: workers must be from 1 to 32\n' >&2
    exit 2
fi

for input; do
    [[ -f $input && -r $input ]] || fail "cannot read a regular input file: $input"
    [[ ! -e $output || ! $input -ef $output ]] || fail "output is also an input file: $output"
done
[[ ! -d $output ]] || fail "output is a directory: $output"

case $output in
    */*) out_dir=${output%/*}; out_dir=${out_dir:-/} ;;
    *) out_dir=. ;;
esac
scratch=$(mktemp -d -- "$out_dir/.report.XXXXXXXX") || fail "cannot stage in $out_dir"
declare -a pids=()
cleanup() {
    local status=$1 pid
    for pid in "${pids[@]}"; do
        wait "$pid" 2>/dev/null || :
    done
    rm -rf -- "$scratch"
    return "$status"
}
trap 'cleanup "$?"' EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
export LC_ALL=C

count_log() {
    local input=$1
    awk -F '\t' '
        NF != 3 || $1 !~ /^[[:alnum:]_.-]+$/ || ($2 != "ok" && $2 != "fail") {
            printf "invalid record at line %d\n", NR > "/dev/stderr"
            exit 2
        }
        $2 == "ok" { counts["k" $1]++ }
        END { for (key in counts) printf "%s\t%d\n", substr(key, 2), counts[key] }
    ' < "$input" || {
        printf 'report: could not summarize %s\n' "$input" >&2
        return 1
    }
}

join_batch() {
    local pid failed=0
    for pid in "${pids[@]}"; do
        wait "$pid" || failed=1
    done
    pids=()
    return "$failed"
}

part=0
for input; do
    count_log "$input" > "$scratch/part.$part" &
    pids+=("$!")
    ((part += 1))
    if ((${#pids[@]} == jobs)); then
        join_batch || fail "input validation failed"
    fi
done
join_batch || fail "input validation failed"

{
    printf 'service\tok_count\n' &&
    awk -F '\t' '
        { counts["k" $1] += $2 }
        END { for (key in counts) printf "%s\t%d\n", substr(key, 2), counts[key] }
    ' "$scratch"/part.* | sort -t $'\t' -k1,1
} > "$scratch/report.tsv" || fail "cannot assemble report"

command mv -fT -- "$scratch/report.tsv" "$output" || fail "cannot publish $output"
