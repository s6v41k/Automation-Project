// An invite link looks like /register?ref=FRIEND-ABC123. The code is remembered for this
// browser tab only, so it is still there when the visitor reaches the plan page after signing up.
const KEY = "loopcasts_invite";

export function rememberInvite(code) {
  if (code) sessionStorage.setItem(KEY, String(code).slice(0, 30));
}

export function storedInvite() {
  return sessionStorage.getItem(KEY) || "";
}

export function forgetInvite() {
  sessionStorage.removeItem(KEY);
}
