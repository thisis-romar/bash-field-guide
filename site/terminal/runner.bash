#!/bin/bash
# Run one authored exercise in a fresh directory inside the Linux guest.
_guide_mode=$1
_guide_id=$2
[[ $_guide_id =~ ^[a-z0-9-]+$ ]] || exit 2
_guide_root=/lab/steps/$_guide_id
_guide_sandbox=$(mktemp -d) || exit 1
_guide_owner=$BASHPID
# A signaled background job can still be a fork of this shell before its exec.
trap 'if [[ $BASHPID == "$_guide_owner" ]]; then rm -rf -- "$_guide_sandbox"; fi' EXIT
cd "$_guide_sandbox" || exit 1
export HOME=$_guide_sandbox LC_ALL=C
_guide_encode() { /bin/busybox base64 -w 0 "$1"; }
_guide_emit() {
  if [[ $_guide_mode == check ]]; then
    printf '\n@@ROW|%s|%s|%s|' "$_guide_id" "$1" "$2"
    _guide_encode "$_guide_sandbox/.out"; printf '|'; _guide_encode "$_guide_sandbox/.err"; printf '\n'
  else
    cat "$_guide_sandbox/.out"; cat "$_guide_sandbox/.err" >&2
    (( $2 == 0 )) || printf '[exit %s]\n' "$2"
  fi
}
if [[ -d $_guide_root ]]; then
  if [[ -s $_guide_root/setup ]]; then
    if [[ $_guide_mode == play ]]; then printf 'Setup\n'; cat "$_guide_root/setup"; fi
    source "$_guide_root/setup"
  fi
  for _guide_stepfile in "$_guide_root"/[0-9][0-9]; do
    if [[ $_guide_mode == play ]]; then printf '\n$ '; cat "$_guide_stepfile"; fi
    source "$_guide_stepfile" >"$_guide_sandbox/.out" 2>"$_guide_sandbox/.err"
    _guide_result_status=$?
    _guide_emit "${_guide_stepfile##*/}" "$_guide_result_status"
  done
elif [[ -f /lab/$_guide_id.bash ]]; then
  if [[ $_guide_mode == play ]]; then cat "/lab/$_guide_id.bash"; printf '\nOutput\n'; fi
  bash --noprofile --norc "/lab/$_guide_id.bash" >"$_guide_sandbox/.out" 2>"$_guide_sandbox/.err"
  _guide_result_status=$?
  _guide_emit 00 "$_guide_result_status"
else
  printf 'Unknown example: %s\n' "$_guide_id" >&2; exit 2
fi
