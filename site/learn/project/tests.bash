#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
cp -- "$project/events.tsv" "$project/more events.tsv" "$project/malformed.tsv" .
cp -- events.tsv ./-events.tsv

run() {
    bash "$project/report.bash" "$@"
}

expect_status() {
    local expected=$1 code=0
    shift
    "$@" > test.out 2> test.err || code=$?
    [[ $code == "$expected" ]] || {
        printf 'Expected status %s, got %s\n' "$expected" "$code" >&2
        cat test.err >&2
        return 1
    }
}

bash -n "$project/report.bash"
printf 'service\tok_count\napi\t2\ncli\t1\nweb\t1\n' > expected.tsv
run -j 02 -o 'summary report.tsv' -- -events.tsv 'more events.tsv'
cmp -s expected.tsv 'summary report.tsv'

expect_status 1 run -j 2 -o 'summary report.tsv' -- events.tsv malformed.tsv
grep -q 'invalid record at line 2' test.err
cmp -s expected.tsv 'summary report.tsv'
[[ -z $(find . -maxdepth 1 -name '.report.*' -print) ]]

: > empty.tsv
run -o empty-report.tsv -- empty.tsv
printf 'service\tok_count\n' > expected-empty.tsv
cmp -s expected-empty.tsv empty-report.tsv

expect_status 1 run -o 'summary report.tsv' -- missing.tsv
cmp -s expected.tsv 'summary report.tsv'

cp events.tsv copy.tsv
expect_status 1 run -o copy.tsv -- copy.tsv
cmp -s copy.tsv events.tsv

expect_status 2 run -j 0 -o rejected.tsv -- events.tsv
[[ ! -e rejected.tsv ]]

printf '01\tok\tone\n1\tok\tone\n' > numeric.tsv
run -o numeric-report.tsv -- numeric.tsv
printf 'service\tok_count\n01\t1\n1\t1\n' > expected-numeric.tsv
cmp -s expected-numeric.tsv numeric-report.tsv
printf 'Report project: seven checks passed.\n'
