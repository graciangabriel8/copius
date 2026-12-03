<?php
/* Test for the withdrawal's proof and its confirmation link (api/_pay.php): what
   a form becomes on receipt, and the link's check. No database, no network:
   php tools/test-withdraw.php exits 0 when every case holds. Before the fix the
   address alone applied a withdrawal at once, and withdraw_route() did not exist. */
declare(strict_types=1);
date_default_timezone_set('Europe/Paris');
require __DIR__ . '/../api/_pay.php';   // definitions only: nothing in it runs on load

if (!function_exists('withdraw_route') || !function_exists('wconfirm_check')) { echo "FAIL the withdrawal's proof check is missing\n"; exit(1); }
$fail = 0;
function is_(string $name, $got, $want): void {
    global $fail;
    if ($got === $want) { echo "ok   $name\n"; return; }
    echo "FAIL $name: got " . var_export($got, true) . ', want ' . var_export($want, true) . "\n"; $fail = 1;
}

// withdraw_route(subscription matched or null, late, ref typed, the session's address or null, its order's CGV version)
$sub = ['id' => 'sub_1', 'email' => 'a@example.com'];
is_('no match',                         withdraw_route(null, false, false, null, '2026-12-03'), 'no_match');
is_('signed in, no match',              withdraw_route(null, false, false, 'a@example.com', '2026-12-03'), 'no_match');
is_('address alone waits for the link', withdraw_route($sub, false, false, null, '2026-12-03'), 'unconfirmed');
is_('signed in as another address',     withdraw_route($sub, false, false, 'b@example.com', '2026-12-03'), 'unconfirmed');
is_('reference applies at once',        withdraw_route($sub, false, true, null, '2026-12-03'), 'received');
is_('signed in as the subscriber',      withdraw_route($sub, false, false, 'a@example.com', '2026-12-03'), 'received');
is_('out of time applies nothing',      withdraw_route($sub, true, false, null, '2026-12-03'), 'out_of_time');
is_('out of time even with proof',      withdraw_route($sub, true, true, 'a@example.com', '2026-12-03'), 'out_of_time');

is_('older CGV: address alone applies', withdraw_route($sub, false, false, null, '2026-11-05'), 'received');
is_('unknown CGV: applies as before',   withdraw_route($sub, false, false, null, ''), 'received');
is_('older CGV, out of time',           withdraw_route($sub, true, false, null, '2026-11-05'), 'out_of_time');
is_('later CGV still waits',            withdraw_route($sub, false, false, null, '2027-01-01'), 'unconfirmed');
$key = str_repeat("k", 32); $at = 1796000000;
$w = ['id' => '41', 'received_at' => (string)$at, 'outcome' => 'unconfirmed'];   // as PDO returns it
$tok = wconfirm_token($key, 41, $at);
is_('valid link',                       wconfirm_check($key, $tok, $w, $at + 60), 'ok');
is_('valid on its last second',         wconfirm_check($key, $tok, $w, $at + WCONFIRM_LIFE), 'ok');
is_('expired',                          wconfirm_check($key, $tok, $w, $at + WCONFIRM_LIFE + 1), 'expired');
is_('one character changed',            wconfirm_check($key, substr($tok, 0, -1) . (substr($tok, -1) === '0' ? '1' : '0'), $w, $at), 'bad');
is_('another key',                      wconfirm_check(str_repeat("x", 32), $tok, $w, $at), 'bad');
is_("another declaration's link",       wconfirm_check($key, wconfirm_token($key, 42, $at), $w, $at), 'bad');
is_('same id, another receipt time',    wconfirm_check($key, wconfirm_token($key, 41, $at - 1), $w, $at), 'bad');
is_('no such declaration',              wconfirm_check($key, $tok, null, $at), 'bad');
is_('malformed',                        wconfirm_check($key, '41.' . str_repeat('g', 64), $w, $at), 'bad');

/* Two clicks: the first finds it unconfirmed and applies it, which moves it to
   « received » (confirm_withdrawal()'s guarded UPDATE); the second finds it
   used and applies nothing, before or after the link expires. */
$applied = 0;
foreach ([1, 2] as $click) {
    if (wconfirm_check($key, $tok, $w, $at + 60) === 'ok') { $applied++; $w['outcome'] = 'received'; }
}
is_('two clicks apply once',            $applied, 1);
is_('a used link stays used',           wconfirm_check($key, $tok, $w, $at + 60), 'used');
is_('used, then expired: still used',   wconfirm_check($key, $tok, $w, $at + WCONFIRM_LIFE + 1), 'used');
$w['outcome'] = 'done';
is_('applied and refunded: used',       wconfirm_check($key, $tok, $w, $at + 60), 'used');
exit($fail);
