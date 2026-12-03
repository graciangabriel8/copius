<?php
/* POST {name, email, ref?, lang}: « Renoncer au contrat ici » (DESIGN-PAYMENT.md
   section 7, CGV article 7). Recorded first, its time of receipt the one that
   counts. Within the 14 days, sent with the subscription's reference or by a
   reader signed in with its address, access closes at once (withdrawn_at), then
   the subscription ends and every payment is refunded in full. Matched by the
   address alone, it waits for the link mailed to that address
   (withdraw_route(), withdraw-confirm.php). The answer is the same whatever
   happens; the acknowledgement goes to the typed address (one that matched
   nothing gets a short one, at most three a day). */
declare(strict_types=1);
require __DIR__ . '/_lib.php';
require __DIR__ . '/_mail.php';
require __DIR__ . '/_pay.php';

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') { json_out(405); exit; }
$in = json_input();
if ($in === null) { log_api('refused'); exit; }
$ip = rk('w:' . ip_key());
if (cfg('per_ip_limits')) {
    if (!under($ip, 10, 50)) { json_out(429); log_api('ip_limit'); exit; }
    hit($ip);
}

$name = trim((string)($in['name'] ?? ''));
$addr = normal_address((string)($in['email'] ?? ''));
$ref = strtolower(trim((string)($in['ref'] ?? '')));
$lang = ($in['lang'] ?? '') === 'en' ? 'en' : 'fr';
if ($name === '' || mb_strlen($name) > 200 || !mb_check_encoding($name, 'UTF-8') || $addr === null || ($ref !== '' && !preg_match('/^[0-9a-f]{32}$/', $ref))) {
    json_out(400); log_api('invalid'); exit;
}
$per = rk('cw:' . $addr . '|i:' . ip_key());
if (!under($per, 3, 5)) { json_out(429); log_api('address_limit'); exit; }
hit($per);

$sub = match_sub($ref, $addr, 'withdrawal');
$late = $sub && today() > withdraw_deadline((string)($sub['started'] ?? today()));
/* A reference that matched proves it with the address; without one, a session
   signed in with the subscription's address does. Read whatever matched, so a
   refreshed cookie never tells a match from none. */
$s = current_session();
$cgv = $sub ? (string)(q('SELECT cgv_version FROM orders WHERE id = ?', [(string)$sub['order_id']])->fetchColumn() ?: '') : '';
$route = withdraw_route($sub, $late, $ref !== '', $s === null ? null : (string)$s['email'], $cgv);
$at = now();
$id = tx(function () use ($at, $name, $addr, $ref, $lang, $sub, $route) {
    $left = $route === 'received' ? close_access((string)$sub['id'], $at) : 0;
    q('INSERT INTO withdrawals (received_at, name, email, ref, lang, subscription, outcome, refund_cents) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
      [$at, $name, $addr, $ref, $lang, $sub['id'] ?? null, $route, $left]);
    return (int)db()->lastInsertId();
});
/* Its first payment not recorded yet, the refund below cannot see it. */
if ($route === 'received' && $sub['started'] === null) alert('nostart:' . $id, "Withdrawal #$id for {$sub['id']} came before its first payment was recorded: check that the payment is refunded.");
json_out(200, ['ok' => true, 'at' => $at]);
ignore_user_abort(true);
if (function_exists('fastcgi_finish_request')) fastcgi_finish_request();

finish_withdrawal($id);
log_api('withdraw_' . row('withdrawals', $id)['outcome']);
send_outbox(5, $T0 + 140, $sub ? (string)$sub['order_id'] : 'w:' . $id);
