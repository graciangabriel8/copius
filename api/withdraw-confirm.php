<?php
/* POST {t}: the link a withdrawal matched by its address alone sent to that
   address (withdraw.php, finish_withdrawal()), used from /renoncer/ with a
   button, so a mail scanner opening the link applies nothing. A valid token
   applies the withdrawal as of its receipt, once: a second use answers the
   same and does nothing (confirm_withdrawal()). An expired one applies nothing
   and tells Gabriel, since the declaration may still count (L221-21). */
declare(strict_types=1);
require __DIR__ . '/_lib.php';
require __DIR__ . '/_mail.php';
require __DIR__ . '/_pay.php';

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') { json_out(405); exit; }
$in = json_input();
if ($in === null) { log_api('refused'); exit; }
$ip = rk('wc:' . ip_key());
if (!under($ip, 10, 50)) { json_out(429); log_api('ip_limit'); exit; }
hit($ip);

$t = (string)($in['t'] ?? '');
$w = preg_match('/^([1-9][0-9]{0,9})\./', $t, $m) ? row('withdrawals', (int)$m[1]) : null;
$state = wconfirm_check($KEY, $t, $w, now());
if ($state === 'bad') { json_out(404); log_api('bad'); exit; }
$at = (int)$w['received_at'];
if ($state === 'expired') {
    alert('wexpired:' . $w['id'], "The confirmation link of withdrawal #{$w['id']} ({$w['subscription']}, {$w['email']}, received " . date('Y-m-d H:i', $at) .
        ') was used after it expired: nothing was applied. If the statement was the customer\'s, it counts from its receipt (L221-21): apply it by hand and reply to them.');
    json_out(410, ['at' => $at]); log_api('expired'); exit;
}
$applied = $state === 'ok' && tx(fn() => confirm_withdrawal($w));
json_out(200, ['ok' => true, 'at' => $at]);
ignore_user_abort(true);
if (function_exists('fastcgi_finish_request')) fastcgi_finish_request();

if (!$applied) { log_api('withdraw_confirm_used'); exit; }
$sub = row('subscriptions', (string)$w['subscription']);   // an unconfirmed withdrawal always has one: both are purged together
/* Its first payment not recorded yet, the refund below cannot see it. */
if ($sub['started'] === null) alert('nostart:' . $w['id'], "Withdrawal #{$w['id']} for {$sub['id']} was confirmed before its first payment was recorded: check that the payment is refunded.");
finish_withdrawal((int)$w['id']);
log_api('withdraw_confirm_' . row('withdrawals', $w['id'])['outcome']);
send_outbox(5, $T0 + 140, (string)$sub['order_id']);
