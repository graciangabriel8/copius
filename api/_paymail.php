<?php
/* The payment mails (DESIGN-PAYMENT.md section 6), built when the outbox sends
   them: one word set per language, and one layout, the sign-in mail's, from
   which both the plain text and the HTML are made. French spacing before
   « : ; ? ! » and inside guillemets is added by nb(), so the words below are
   typed with plain spaces. A request that matched no subscription is answered
   without repeating anything its sender typed but the reference, so the forms
   cannot carry a stranger's words to anyone. */
declare(strict_types=1);

const PAY_TEXT = [
    'fr' => [
        'hello' => 'Bonjour,',
        'plan_monthly' => 'Version complète de Copius — formule mensuelle : 5,90 € par mois, sans durée minimale, renouvelée chaque mois jusqu’à résiliation.',
        'plan_yearly' => 'Version complète de Copius — formule annuelle : 49 € pour un an, engagement d’un an, reconduite chaque année sauf refus de votre part.',
        'submit_monthly' => '5,90 € par mois, sans durée minimale, renouvelé chaque mois jusqu’à résiliation. Vous pouvez vous rétracter pendant 14 jours.',
        'submit_yearly' => '49 € pour un an, engagement d’un an, reconduit chaque année sauf refus de votre part. Vous pouvez vous rétracter pendant 14 jours.',
        'submit_trial_monthly' => '{n} jours gratuits : rien n’est prélevé aujourd’hui. Sans résiliation avant le {d}, 5,90 € seront prélevés à la fin de l’essai, puis chaque mois, sans durée minimale. Vous pouvez vous rétracter pendant 14 jours à compter d’aujourd’hui.',
        'submit_trial_yearly' => '{n} jours gratuits : rien n’est prélevé aujourd’hui. Sans résiliation avant le {d}, 49 € seront prélevés à la fin de l’essai pour un an ferme, puis l’abonnement est reconduit chaque année sauf refus de votre part. Vous pouvez vous rétracter pendant 14 jours à compter d’aujourd’hui.',
        'vat' => 'TVA non applicable, article 293 B du CGI',
        'signin' => 'Me connecter',
        'signin_note' => 'Ce lien est valable 15 minutes et ne sert qu’une fois. Ensuite, demandez-en un nouveau sur copius.fr avec cette adresse.',
        'confirm_subject' => 'Copius : confirmation de votre abonnement',
        'confirm_lead' => 'Merci : votre abonnement à la version complète de Copius est confirmé. Connectez-vous pour y accéder dès maintenant.',
        'confirm_lead_trial' => 'Merci : votre abonnement à la version complète de Copius est confirmé, et ses premiers jours sont gratuits. Connectez-vous pour y accéder dès maintenant.',
        'trial_line' => 'Essai gratuit jusqu’au {d} : rien n’est prélevé avant',
        'first' => 'Premier paiement',
        'trial_cancel' => 'Pour ne rien payer, résiliez avant le {d} avec la fonction [[« Résilier votre contrat »|{u}]] : l’abonnement prend fin avec l’essai et rien n’est prélevé. Nous vous le rappellerons deux jours avant.',
        'year_one_trial' => 'La première année, qui commence à la fin de l’essai, est un engagement ferme : une résiliation pendant cette année prend effet à sa fin. Avant chaque reconduction, nous vous écrivons, entre trois mois et un mois avant la date limite, pour vous rappeler que vous pouvez la refuser.',
        'tend_subject' => 'Copius : votre essai gratuit se termine le {d}',
        'tend_lead' => 'Votre essai gratuit de la version complète de Copius (référence {r}) se termine le {d}. Sans résiliation d’ici là, {a} seront prélevés à la fin de l’essai sur la carte enregistrée, {then}.',
        'tend_then_monthly' => 'puis chaque mois, sans durée minimale',
        'tend_then_yearly' => 'pour un an ferme, puis chaque année sauf refus de votre part',
        'tend_keep' => 'Vous voulez continuer ? Rien à faire.',
        'tend_stop' => 'Vous préférez arrêter ? Résiliez avant le {d} avec la fonction [[« Résilier votre contrat »|{u}]] : rien ne sera prélevé.',
        'confirm_box' => 'Ce que vous avez souscrit :',
        'ref' => 'Référence de l’abonnement',
        'price_paid' => 'Prix payé',
        'start' => 'Début',
        'next' => 'Prochain paiement',
        'accepted' => 'Conditions générales de vente acceptées le {at}, version du {v}',
        'year_one' => 'La première année est un engagement ferme : une résiliation pendant cette année prend effet à sa fin. Avant chaque reconduction, nous vous écrivons, entre trois mois et un mois avant la date limite, pour vous rappeler que vous pouvez la refuser.',
        'withdraw' => 'Vous pouvez vous rétracter jusqu’au {d} inclus, sans motif : fonction [[« Renoncer au contrat ici »|{u}]], formulaire de rétractation à la fin des conditions jointes, ou message à contact@copius.fr. Vous serez intégralement remboursé sous 14 jours.',
        'cancel_any' => 'Vous pouvez résilier à tout moment avec la fonction [[« Résilier votre contrat »|{u}]].',
        'claims' => 'Une réclamation : écrivez à contact@copius.fr ou à Gabriel Gracian-Leroudier, 21 rue des Docteurs Charcot, 42100 Saint-Étienne. Si elle n’aboutit pas, vous pouvez saisir gratuitement le médiateur de la consommation : CM2C, 49 rue de Ponthieu, 75008 Paris, [[cm2c.net|https://www.cm2c.net]].',
        'keep' => 'Vos conditions générales de vente sont jointes en PDF : téléchargez-les et conservez-les. Cet e-mail est l’archive de votre contrat.',
        'already_subject' => 'Copius : vous êtes déjà abonné',
        'already_lead' => 'Quelqu’un, sans doute vous, a voulu souscrire un abonnement à Copius avec cette adresse, qui en a déjà un en cours (référence {r}). Aucun nouvel abonnement n’a été créé et rien n’a été prélevé.',
        'already_signin' => 'Pour vous connecter, demandez un lien sur copius.fr avec cette adresse. Une question : contact@copius.fr.',
        'tused_subject' => 'Copius : votre essai gratuit',
        'tused_lead' => 'Quelqu’un, sans doute vous, a voulu commencer un essai gratuit de Copius avec cette adresse, qui a déjà eu un abonnement. L’essai gratuit n’est proposé qu’une fois par adresse e-mail : aucun abonnement n’a été créé et rien n’a été prélevé.',
        'tused_next' => 'Pour vous abonner sans essai, le premier paiement ayant lieu le jour même, passez par [[cette page de commande|{u}]]. Une question : contact@copius.fr.',
        'failed_subject' => 'Copius : le paiement de votre abonnement n’a pas abouti',
        'failed_lead' => 'Le paiement de {a} pour le renouvellement de votre abonnement (référence {r}) n’a pas abouti. Nous le tenterons à nouveau dans les prochains jours.',
        'failed_keep' => 'Vous gardez l’accès à la version complète jusqu’au {d}. Sans paiement d’ici là, l’abonnement prend fin, sans aucun frais.',
        'failed_bank' => 'Votre banque demande peut-être une validation : dans ce cas, passez par le lien ci-dessous, remettez la même carte et validez chez elle.',
        'failed_pay' => 'Payer par carte',
        'failed_lead_trial' => 'Votre essai gratuit est terminé, et le premier paiement de {a} pour votre abonnement (référence {r}) n’a pas abouti. Nous le tenterons à nouveau dans les prochains jours.',
        'failed_keep_trial' => 'En attendant, l’accès à la version complète est suspendu : il revient dès que le paiement passe. Sans paiement d’ici le {d}, l’abonnement prend fin, sans aucun frais.',
        'cack_subject' => 'Copius : accusé de réception de votre résiliation',
        'cack_lead' => 'Nous avons bien reçu, le {at}, votre demande de résiliation :',
        'cack_lead_nomatch' => 'Nous avons bien reçu, le {at}, une demande de résiliation pour la référence {r}, envoyée avec cette adresse.',
        'cack_lead_nomatch_noref' => 'Nous avons bien reçu, le {at}, une demande de résiliation envoyée avec cette adresse, sans référence d’abonnement.',
        'name' => 'Nom',
        'email' => 'Adresse e-mail',
        'wish' => 'Date de fin demandée',
        'motif_given' => 'oui (non repris ici)',
        'wish_period_end' => 'à la fin de la période en cours',
        'wish_early' => 'le {d}',
        'motif' => 'Motif indiqué',
        'cack_end' => 'Votre abonnement prend fin le {d}. Jusque-là, vous gardez l’accès à la version complète ; ensuite, seule la version gratuite reste accessible. Aucun paiement ne sera plus prélevé.',
        'cack_now' => 'La période payée étant terminée et la suivante pas encore payée, votre abonnement prend fin aujourd’hui, le {d} : aucun paiement ne sera plus prélevé, et seule la version gratuite reste accessible.',
        'cack_year' => 'Pendant la première année de la formule annuelle, la résiliation prend effet à la fin de cette année (article 9.3 des conditions générales de vente).',
        'cack_late' => 'La date demandée n’était pas possible (au plus tard 10 jours après votre demande, avant la fin de la période payée) : la résiliation prend effet à la fin de la période en cours.',
        'cack_motif' => 'Vous avez indiqué un motif : nous l’examinons et revenons vers vous par e-mail. Pensez à envoyer le justificatif à contact@copius.fr ou par courrier à Gabriel Gracian-Leroudier, 21 rue des Docteurs Charcot, 42100 Saint-Étienne.',
        'cack_already' => 'Une résiliation de cet abonnement était déjà enregistrée : il prend fin le {d}, comme indiqué alors. Pour changer cette date, écrivez à contact@copius.fr.',
        'cack_already_open' => 'Une résiliation de cet abonnement était déjà enregistrée : son accusé de réception vous donne la date de fin. Pour la changer, écrivez à contact@copius.fr.',
        'refund' => 'Nous vous remboursons {a} sur votre carte au plus tard le {d}.',
        'ended' => 'Cet abonnement avait déjà pris fin : aucun paiement ne sera plus prélevé.',
        'nomatch' => 'Nous n’avons pas pu rapprocher cette référence et cette adresse d’un abonnement. Vérifiez la référence, qui figure dans l’e-mail de confirmation, ou écrivez-nous à contact@copius.fr : votre demande reste enregistrée à la date ci-dessus.',
        'nomatch_noref' => 'Nous n’avons trouvé aucun abonnement à cette adresse. Vérifiez que c’est bien celle de l’abonnement, ou écrivez-nous à contact@copius.fr : votre demande reste enregistrée à la date ci-dessus.',
        'wack_subject' => 'Copius : accusé de réception de votre rétractation',
        'wack_lead' => 'Nous avons bien reçu votre rétractation, envoyée le {at} :',
        'wack_lead_nomatch' => 'Nous avons bien reçu, le {at}, une rétractation pour la référence {r}, envoyée avec cette adresse.',
        'wack_lead_nomatch_noref' => 'Nous avons bien reçu, le {at}, une rétractation envoyée avec cette adresse, sans référence d’abonnement.',
        'wack_text' => 'Je vous notifie par la présente ma rétractation du contrat d’abonnement à la version complète de Copius, référence {r}.',
        'wack_text_noref' => 'Je vous notifie par la présente ma rétractation du contrat d’abonnement à la version complète de Copius.',
        'name_declared' => 'Nom indiqué dans la déclaration',
        'wack_notyou' => 'Ce n’est pas vous qui avez envoyé cette rétractation ? Écrivez-nous aussitôt à contact@copius.fr.',
        'cack_notyou' => 'Ce n’est pas vous qui avez envoyé cette résiliation ? Écrivez-nous aussitôt à contact@copius.fr.',
        'wack_done' => 'Votre accès à la version complète est fermé et aucun paiement ne sera plus prélevé.',
        'wack_late' => 'Le délai de rétractation de cet abonnement a pris fin le {d} : votre demande ne peut donc pas valoir rétractation. Pour mettre fin à l’abonnement, utilisez la fonction « Résilier votre contrat » ({u}). Une question : contact@copius.fr.',
        'wconf_subject' => 'Copius : confirmez votre rétractation',
        'wconf_lead' => 'Nous avons bien reçu, le {at}, une rétractation envoyée avec cette adresse, sans la référence de l’abonnement :',
        'wconf_ask' => 'Pour qu’elle s’applique, confirmez-la avec le bouton ci-dessous, au plus tard le {d}. Elle vaut à la date de sa réception, ci-dessus, et non à celle de la confirmation : votre accès à la version complète se ferme alors, et nous vous remboursons la totalité du prix payé au plus tard 14 jours après sa réception. Tant qu’elle n’est pas confirmée, rien ne change.',
        'wconf_btn' => 'Confirmer la rétractation',
        'wconf_notyou' => 'Ce n’est pas vous qui avez envoyé cette rétractation ? Ne faites rien : votre abonnement continue. Une question : contact@copius.fr.',
        'notice_subject' => 'Copius : votre abonnement annuel sera reconduit le {d}',
        'notice_box' => 'Date limite pour refuser la reconduction : {d}',
        'notice_text' => 'Votre abonnement annuel à la version complète de Copius (référence {r}) sera reconduit pour un an le {renew}, au prix de {a} ({vat}). Si vous ne souhaitez pas le reconduire, utilisez la fonction « Résilier votre contrat » au plus tard à la date limite ci-dessus, ce jour compris : {u}. Sans refus de votre part, votre carte sera débitée le {renew}.',
        'bye' => 'Bonne lecture, et bonne cuisine.',
        'seller' => 'Copius · Gabriel Gracian-Leroudier, entrepreneur individuel (Nokime) · 21 rue des Docteurs Charcot, 42100 Saint-Étienne · SIREN 130 694 615, RCS Saint-Étienne · contact@copius.fr',
        'months' => ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
    ],
    'en' => [
        'hello' => 'Hello,',
        'plan_monthly' => 'Copius full version, monthly plan: €5.90 a month, no minimum term, renewed each month until you cancel.',
        'plan_yearly' => 'Copius full version, yearly plan: €49 for a year, a one-year commitment, renewed each year unless you refuse.',
        'submit_monthly' => '€5.90 a month, no minimum term, renewed each month until you cancel. You may withdraw within 14 days.',
        'submit_yearly' => '€49 for a year, a one-year commitment, renewed each year unless you refuse. You may withdraw within 14 days.',
        'submit_trial_monthly' => '{n} days free: nothing is charged today. Unless you cancel before {d}, €5.90 will be charged when the trial ends, then every month, with no minimum term. You may withdraw within 14 days from today.',
        'submit_trial_yearly' => '{n} days free: nothing is charged today. Unless you cancel before {d}, €49 will be charged when the trial ends for a firm year, then the subscription renews each year unless you refuse. You may withdraw within 14 days from today.',
        'vat' => 'VAT not applicable, article 293 B of the French tax code',
        'signin' => 'Sign me in',
        'signin_note' => 'This link is valid once, for 15 minutes. After that, ask for a new one on copius.fr with this address.',
        'confirm_subject' => 'Copius: your subscription is confirmed',
        'confirm_lead' => 'Thank you: your subscription to the full version of Copius is confirmed. Sign in to use it right away.',
        'confirm_lead_trial' => 'Thank you: your subscription to the full version of Copius is confirmed, and its first days are free. Sign in to use it right away.',
        'trial_line' => 'Free trial until {d}: nothing is charged before then',
        'first' => 'First payment',
        'trial_cancel' => 'To pay nothing, cancel before {d} with the [[“Cancel your contract”|{u}]] function: the subscription ends with the trial and nothing is charged. We will remind you two days before.',
        'year_one_trial' => 'The first year, which starts when the trial ends, is a firm commitment: cancelling during that year takes effect at its end. Before each renewal, we write to you, between three months and one month before the deadline, to remind you that you may refuse it.',
        'tend_subject' => 'Copius: your free trial ends on {d}',
        'tend_lead' => 'Your free trial of the full version of Copius (reference {r}) ends on {d}. Unless you cancel by then, {a} will be charged when the trial ends to the card on file, {then}.',
        'tend_then_monthly' => 'then every month, with no minimum term',
        'tend_then_yearly' => 'for a firm year, then each year unless you refuse',
        'tend_keep' => 'Want to carry on? Nothing to do.',
        'tend_stop' => 'Rather stop? Cancel before {d} with the [[“Cancel your contract”|{u}]] function: nothing will be charged.',
        'confirm_box' => 'What you subscribed to:',
        'ref' => 'Subscription reference',
        'price_paid' => 'Price paid',
        'start' => 'Start',
        'next' => 'Next payment',
        'accepted' => 'Terms of sale accepted on {at}, version of {v}',
        'year_one' => 'The first year is a firm commitment: cancelling during it takes effect at its end. Before each renewal we write to you, between three months and one month before the deadline, to remind you that you can refuse it.',
        'withdraw' => 'You may withdraw until {d} inclusive, without giving a reason: the [[“Withdraw from contract here”|{u}]] function, the withdrawal form at the end of the attached terms, or a message to contact@copius.fr. You will be refunded in full within 14 days.',
        'cancel_any' => 'You can cancel at any time with the [[“Cancel your contract”|{u}]] function.',
        'claims' => 'A complaint? Write to contact@copius.fr or to Gabriel Gracian-Leroudier, 21 rue des Docteurs Charcot, 42100 Saint-Étienne, France. If that does not settle it, you may turn, free of charge, to the consumer mediator: CM2C, 49 rue de Ponthieu, 75008 Paris, [[cm2c.net|https://www.cm2c.net]].',
        'keep' => 'Your terms of sale are attached as a PDF, in French, the binding text: download and keep them. This email is the record of your contract.',
        'already_subject' => 'Copius: you already subscribe',
        'already_lead' => 'Someone, most likely you, tried to subscribe to Copius with this address, which already has a subscription running (reference {r}). No new subscription was created and nothing was charged.',
        'already_signin' => 'To sign in, ask for a link on copius.fr with this address. Any question: contact@copius.fr.',
        'tused_subject' => 'Copius: your free trial',
        'tused_lead' => 'Someone, most likely you, tried to start a free trial of Copius with this address, which has had a subscription before. The free trial is offered once per email address: no subscription was created and nothing was charged.',
        'tused_next' => 'To subscribe without a trial, with the first payment on the day, use [[this order page|{u}]]. Any question: contact@copius.fr.',
        'failed_subject' => 'Copius: the payment for your subscription did not go through',
        'failed_lead' => 'The payment of {a} renewing your subscription (reference {r}) did not go through. We will try again over the next few days.',
        'failed_keep' => 'You keep the full version until {d}. Without a payment by then, the subscription ends, at no cost.',
        'failed_bank' => 'Your bank may be asking you to approve this payment: if so, use the link below, enter the same card again and approve it with your bank.',
        'failed_pay' => 'Pay by card',
        'failed_lead_trial' => 'Your free trial is over, and the first payment of {a} for your subscription (reference {r}) did not go through. We will try again in the coming days.',
        'failed_keep_trial' => 'Until then, the full version is paused: it comes back as soon as the payment goes through. Without a payment by {d}, the subscription ends, at no cost.',
        'cack_subject' => 'Copius: acknowledgement of your cancellation',
        'cack_lead' => 'We received your cancellation request on {at}:',
        'cack_lead_nomatch' => 'We received, on {at}, a cancellation request for reference {r}, sent with this address.',
        'cack_lead_nomatch_noref' => 'We received, on {at}, a cancellation request sent with this address, without a subscription reference.',
        'name' => 'Name',
        'email' => 'Email address',
        'wish' => 'End date requested',
        'motif_given' => 'yes (not repeated here)',
        'wish_period_end' => 'at the end of the current period',
        'wish_early' => 'on {d}',
        'motif' => 'Reason given',
        'cack_end' => 'Your subscription ends on {d}. Until then you keep the full version; after that, only the free version remains. No further payment will be taken.',
        'cack_now' => 'As the paid period is over and the next one is not paid yet, your subscription ends today, {d}: no further payment will be taken, and only the free version remains.',
        'cack_year' => 'During the first year of the yearly plan, cancelling takes effect at the end of that year (article 9.3 of the terms of sale).',
        'cack_late' => 'The date requested was not possible (at most 10 days after your request, before the paid period ends): the cancellation takes effect at the end of the current period.',
        'cack_motif' => 'You gave a reason: we are looking into it and will reply by email. Remember to send the supporting document to contact@copius.fr or by post to Gabriel Gracian-Leroudier, 21 rue des Docteurs Charcot, 42100 Saint-Étienne, France.',
        'cack_already' => 'A cancellation of this subscription was already recorded: it ends on {d}, as stated then. To change that date, write to contact@copius.fr.',
        'cack_already_open' => 'A cancellation of this subscription was already recorded: its acknowledgement gives you the end date. To change it, write to contact@copius.fr.',
        'refund' => 'We will refund {a} to your card by {d} at the latest.',
        'ended' => 'This subscription had already ended: no further payment will be taken.',
        'nomatch' => 'We could not match this reference and this address to a subscription. Check the reference, which is in the confirmation email, or write to contact@copius.fr: your request stays on record at the date above.',
        'nomatch_noref' => 'We found no subscription at this address. Check that it is the one the subscription uses, or write to contact@copius.fr: your request stays on record at the date above.',
        'wack_subject' => 'Copius: acknowledgement of your withdrawal',
        'wack_lead' => 'We received your withdrawal, sent on {at}:',
        'wack_lead_nomatch' => 'We received, on {at}, a withdrawal for reference {r}, sent with this address.',
        'wack_lead_nomatch_noref' => 'We received, on {at}, a withdrawal sent with this address, without a subscription reference.',
        'wack_text' => 'I hereby give notice that I withdraw from the subscription contract for the full version of Copius, reference {r}.',
        'wack_text_noref' => 'I hereby give notice that I withdraw from the subscription contract for the full version of Copius.',
        'name_declared' => 'Name given in the statement',
        'wack_notyou' => 'You did not send this withdrawal? Write to contact@copius.fr at once.',
        'cack_notyou' => 'You did not send this cancellation? Write to contact@copius.fr at once.',
        'wack_done' => 'Your access to the full version is closed and no further payment will be taken.',
        'wack_late' => 'The withdrawal period for this subscription ended on {d}, so your request cannot count as a withdrawal. To end the subscription, use the “Cancel your contract” function ({u}). Any question: contact@copius.fr.',
        'wconf_subject' => 'Copius: confirm your withdrawal',
        'wconf_lead' => 'We received, on {at}, a withdrawal sent with this address, without the subscription reference:',
        'wconf_ask' => 'For it to apply, confirm it with the button below by {d} at the latest. It counts from the date we received it, above, not from the confirmation: your access to the full version then closes, and we refund the full price paid within 14 days of its receipt. Until it is confirmed, nothing changes.',
        'wconf_btn' => 'Confirm withdrawal',
        'wconf_notyou' => 'You did not send this withdrawal? Do nothing: your subscription carries on. Any question: contact@copius.fr.',
        'notice_subject' => 'Copius: your yearly subscription renews on {d}',
        'notice_box' => 'Deadline to refuse the renewal: {d}',
        'notice_text' => 'Your yearly subscription to the full version of Copius (reference {r}) will renew for one year on {renew}, at {a} ({vat}). If you do not want it renewed, use the “Cancel your contract” function by the deadline above, that day included: {u}. Unless you refuse, your card will be charged on {renew}.',
        'bye' => 'Happy reading, and happy cooking.',
        'seller' => 'Copius · Gabriel Gracian-Leroudier, sole trader (entrepreneur individuel, EI) (Nokime) · 21 rue des Docteurs Charcot, 42100 Saint-Étienne, France · SIREN 130 694 615, RCS Saint-Étienne · contact@copius.fr',
        'months' => ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
    ],
];

/* French spacing: a no-break space before a colon and a euro sign, a narrow one
   before ; ? ! and inside guillemets. Plain spaces only, so URLs are never touched. */
function nb(string $s, string $lang): string {
    if ($lang !== 'fr') return $s;
    return strtr($s, [' :' => "\u{00A0}:", ' ;' => "\u{202F};", ' ?' => "\u{202F}?", ' !' => "\u{202F}!",
        '« ' => "«\u{202F}", ' »' => "\u{202F}»", ' €' => "\u{00A0}€"]);
}

/* The CGV of a version as a PDF: the file /cgv/ links for download, built by
   tools/build-cgv.py, and the one the confirmation attaches. */
function cgv_pdf(string $version, string $lang): string {
    return dirname(__DIR__) . '/cgv/copius-cgv-' . basename($version) . '-' . $lang . '.pdf';
}

/* A label's colon: French takes a no-break space before it, English none. */
function colon(string $lang): string { return $lang === 'fr' ? "\u{00A0}: " : ': '; }

function fmt_date(string $d, string $lang): string {
    $t = strtotime($d);
    if ($t === false) throw new InvalidArgumentException('not a date');
    $m = PAY_TEXT[$lang]['months'][(int)date('n', $t) - 1];
    return ($lang === 'fr' && date('j', $t) === '1' ? '1er' : date('j', $t)) . " $m " . date('Y', $t);
}

function fmt_at(int $ts, string $lang): string {
    return fmt_date(date('Y-m-d', $ts), $lang) . ($lang === 'fr' ? ' à ' . date('G', $ts) . "\u{00A0}h\u{00A0}" . date('i', $ts) : ' at ' . date('H:i', $ts) . ' (Paris)');
}

function fmt_money(int $cents, string $lang): string {
    $n = number_format($cents / 100, $cents % 100 ? 2 : 0, $lang === 'fr' ? ',' : '.', '');
    return $lang === 'fr' ? "$n €" : "€$n";
}

/* The message for one outbox row, or null when it cannot be built (a header
   value with a line break, the CGV file missing). */
function pay_mail(array $row): ?array {
    $lang = $row['lang'] === 'en' ? 'en' : 'fr';
    $t = PAY_TEXT[$lang];
    $p = json_decode((string)$row['payload'], true) ?: [];
    $f = fn(string $k, array $v = []): string => nb(strtr($t[$k], $v), $lang);
    $money = fn(int $c): string => nb(fmt_money($c, $lang), $lang);
    $o = (string)cfg('origin');
    $b = [];       // blocks: [p, text] [box, lines] [btn, label, url] [small, text]
    $files = [];
    $bye = false;
    switch ($row['kind']) {
    case 'confirm':
        $subject = $t['confirm_subject'];
        $r = (string)$row['ref'];
        $b[] = ['p', $t['hello']];
        $trial = (int)$p['cents'] === 0;              // a free trial's €0 first invoice
        $b[] = ['p', $f($trial ? 'confirm_lead_trial' : 'confirm_lead')];
        [$link, $code] = signin_link((string)$row['to_addr'], $lang);
        $b[] = ['btn', $t['signin'], $link];
        $b[] = ['small', $f('signin_note')];
        $b[] = ['code', MAIL_TEXT[$lang]['code'], $code];
        $b[] = ['p', $f('confirm_box')];
        $b[] = ['box', [
            $f('ref') . colon($lang) . $r,
            $f('plan_' . $p['plan']),
            $trial ? $f('trial_line', ['{d}' => fmt_date($p['next'], $lang)])
                   : $f('price_paid') . colon($lang) . $money((int)$p['cents']) . ' (' . $t['vat'] . ')',
            $f('start') . colon($lang) . fmt_date($p['started'], $lang),
            $f($trial ? 'first' : 'next') . colon($lang) . fmt_date($p['next'], $lang) . ', ' . $money(PLANS[$p['plan']]['cents']) . ($trial ? ' (' . $t['vat'] . ')' : ''),
            $f('accepted', ['{at}' => fmt_at((int)$p['cgv_at'], $lang), '{v}' => fmt_date((string)$p['cgv'], $lang)]),
        ]];
        $b[] = ['p', $t['bye']];
        /* What the law asks the confirmation to carry (L221-13), whole but quiet:
           after a rule, in the small type, every word kept. */
        $b[] = ['rule'];
        if ($trial) $b[] = ['small', $f('trial_cancel', ['{d}' => fmt_date($p['next'], $lang), '{u}' => "$o/resilier/#r=$r"])];
        if ($p['plan'] === 'yearly') $b[] = ['small', $f($trial ? 'year_one_trial' : 'year_one')];
        $b[] = ['small', $f('withdraw', ['{d}' => fmt_date(withdraw_deadline($p['started']), $lang), '{u}' => "$o/renoncer/#r=$r"])];
        $b[] = ['small', $f('cancel_any', ['{u}' => "$o/resilier/#r=$r"])];
        $b[] = ['small', $f('keep')];
        $b[] = ['small', $f('claims')];
        $v = basename((string)$p['cgv']);
        foreach (['fr', 'en'] as $cl) {
            $pdf = @file_get_contents(cgv_pdf($v, $cl));
            if (is_string($pdf) && strncmp($pdf, '%PDF', 4) === 0) $files[] = ["copius-cgv-$v-$cl.pdf", 'application/pdf', $pdf];
            elseif ($cl === 'fr') return null;            // never a confirmation without its CGV
            if ($lang === 'fr') break;
        }
        break;
    case 'already':
        $subject = $t['already_subject'];
        $b[] = ['p', $t['hello']];
        $b[] = ['p', $f('already_lead', ['{r}' => $p['ref']])];
        $b[] = ['p', $f('already_signin')];
        break;
    case 'trial_used':
        $subject = $t['tused_subject'];
        $b[] = ['p', $t['hello']];
        $b[] = ['p', $f('tused_lead')];
        $b[] = ['p', $f('tused_next', ['{u}' => "$o/commande/#sans-essai"])];
        break;
    case 'failed':
        $subject = $t['failed_subject'];
        $b[] = ['p', $t['hello']];
        $tr = !empty($p['trial']);
        $b[] = ['p', $f($tr ? 'failed_lead_trial' : 'failed_lead', ['{a}' => $money((int)$p['cents']), '{r}' => $p['ref']])];
        $b[] = ['p', $f($tr ? 'failed_keep_trial' : 'failed_keep', ['{d}' => fmt_date($p['until'], $lang)])];
        if (preg_match('#^https://[\x21-\x7e]+$#', (string)($p['pay'] ?? ''))) {
            $b[] = ['p', $f('failed_bank')];
            $b[] = ['btn', $t['failed_pay'], $p['pay']];
        }
        break;
    case 'cancel_ack':
        $subject = $t['cack_subject'];
        $b[] = ['p', $t['hello']];
        $wish = $p['choice'] === 'early' && $p['date'] ? $f('wish_early', ['{d}' => fmt_date($p['date'], $lang)]) : $t['wish_period_end'];
        if (!$p['matched']) {
            $noref = $p['ref'] === '';
            $b[] = ['p', $f($noref ? 'cack_lead_nomatch_noref' : 'cack_lead_nomatch', ['{at}' => fmt_at((int)$p['at'], $lang), '{r}' => $p['ref']])];
            $b[] = ['p', $f($noref ? 'nomatch_noref' : 'nomatch')];
            break;
        }
        $b[] = ['p', $f('cack_lead', ['{at}' => fmt_at((int)$p['at'], $lang)])];
        /* Matched by its address alone, a notice may come from anyone who knows it:
           its typed name and reason stay out of the subscriber's mail. */
        $quote = $p['quote'] ?? true;
        $lines = array_merge($quote ? [$t['name'] . colon($lang) . $p['name']] : [], [$t['email'] . colon($lang) . $row['to_addr'],
                  $t['ref'] . colon($lang) . $p['ref'], $t['wish'] . colon($lang) . $wish]);
        if ($p['motif'] !== '') $lines[] = $t['motif'] . colon($lang) . ($quote ? $p['motif'] : $t['motif_given']);
        $b[] = ['box', $lines];
        $end = $p['end'] ? fmt_date((string)$p['end'], $lang) : '';
        if ($p['outcome'] === 'ended_already') { $b[] = ['p', $f('ended')]; break; }
        if ($p['outcome'] === 'already') { $b[] = ['p', $end !== '' ? $f('cack_already', ['{d}' => $end]) : $f('cack_already_open')];
            if ($p['motif'] !== '') $b[] = ['p', $f('cack_motif')];
            break; }
        if ($p['applied'] === 'now') { $b[] = ['p', $f('cack_now', ['{d}' => $end])]; break; }
        $b[] = ['p', $f('cack_end', ['{d}' => $end])];
        if ($p['applied'] === 'year_end') {
            if ($p['choice'] === 'early') $b[] = ['p', $f('cack_year')];
            if ($p['motif'] !== '') $b[] = ['p', $f('cack_motif')];
        } elseif ($p['choice'] === 'early' && $p['applied'] !== 'early') {
            $b[] = ['p', $f('cack_late')];
        }
        if ((int)$p['refund'] > 0) $b[] = ['p', $f('refund', ['{a}' => $money((int)$p['refund']), '{d}' => fmt_date(add_days((string)$p['end'], 14), $lang)])];
        break;
    case 'withdraw_ack':
        $subject = $t['wack_subject'];
        $b[] = ['p', $t['hello']];
        if (!$p['matched']) {
            $noref = $p['ref'] === '';
            $b[] = ['p', $f($noref ? 'wack_lead_nomatch_noref' : 'wack_lead_nomatch', ['{at}' => fmt_at((int)$p['at'], $lang), '{r}' => $p['ref']])];
            $b[] = ['p', $f($noref ? 'nomatch_noref' : 'nomatch')];
            $name = trim(preg_replace('/\s+/u', ' ', (string)($p['name'] ?? '')));   // typed by anyone: one line inside the box
            $b[] = ['box', array_merge([$noref ? $f('wack_text_noref') : $f('wack_text', ['{r}' => $p['ref']])],
                            $name !== '' ? [$t['name_declared'] . colon($lang) . $name] : [],
                            [$t['email'] . colon($lang) . $row['to_addr']])];
            break;
        }
        $b[] = ['p', $f('wack_lead', ['{at}' => fmt_at((int)$p['at'], $lang)])];
        $b[] = ['box', array_merge([$f('wack_text', ['{r}' => $p['ref']])], [(($p['quote'] ?? true) ? $t['name'] : $t['name_declared']) . colon($lang) . trim(preg_replace('/\s+/u', ' ', (string)$p['name']))],
                        [$t['email'] . colon($lang) . $row['to_addr']])];
        if ($p['outcome'] === 'out_of_time') {
            $b[] = ['p', $f('wack_late', ['{d}' => fmt_date((string)$p['deadline'], $lang), '{u}' => "$o/resilier/#r={$p['ref']}"])];
            break;
        }
        $b[] = ['p', $f('wack_done')];
        if ((int)$p['refund'] > 0) $b[] = ['p', $f('refund', ['{a}' => $money((int)$p['refund']),
            '{d}' => fmt_date(add_days(date('Y-m-d', (int)$p['at']), 14), $lang)])];
        break;
    case 'withdraw_confirm':
        /* The acknowledgement (CGV 7.2) of a withdrawal matched by this address
           alone, and the link that applies it. The link is made here from the
           server's key, never stored in the outbox. */
        $subject = $t['wconf_subject'];
        $b[] = ['p', $t['hello']];
        $b[] = ['p', $f('wconf_lead', ['{at}' => fmt_at((int)$p['at'], $lang)])];
        $name = trim(preg_replace('/\s+/u', ' ', (string)$p['name']));   // typed by anyone: one line inside the box
        $b[] = ['box', [$f('wack_text', ['{r}' => $p['ref']]), $t['name_declared'] . colon($lang) . $name, $t['email'] . colon($lang) . $row['to_addr']]];
        $b[] = ['p', $f('wconf_ask', ['{d}' => fmt_at((int)$p['until'], $lang)])];
        $b[] = ['btn', $t['wconf_btn'], "$o/renoncer/#w=" . wconfirm_token((string)$GLOBALS['KEY'], (int)$p['id'], (int)$p['at']) . "&l=$lang"];
        $b[] = ['p', $f('wconf_notyou')];
        break;
    case 'trial_end':
        $d = fmt_date((string)$p['end'], $lang);
        $subject = $f('tend_subject', ['{d}' => $d]);
        $b[] = ['p', $t['hello']];
        $b[] = ['p', $f('tend_lead', ['{r}' => $p['ref'], '{d}' => $d, '{a}' => $money((int)$p['cents']), '{then}' => $t['tend_then_' . $p['plan']]])];
        $b[] = ['p', $f('tend_keep')];
        $b[] = ['p', $f('tend_stop', ['{d}' => $d, '{u}' => "$o/resilier/#r={$p['ref']}"])];
        $bye = true;
        break;
    case 'notice':
        $subject = $f('notice_subject', ['{d}' => fmt_date($p['renews'], $lang)]);
        $b[] = ['p', $t['hello']];
        $b[] = ['box', [$f('notice_box', ['{d}' => fmt_date($p['deadline'], $lang)])]];
        $b[] = ['p', $f('notice_text', ['{r}' => $p['ref'], '{renew}' => fmt_date($p['renews'], $lang),
            '{a}' => $money((int)$p['cents']), '{vat}' => $t['vat'], '{u}' => "$o/resilier/#r={$p['ref']}"])];
        $bye = true;
        break;
    case 'alert':
        $subject = 'Copius: ' . mb_substr(strtok((string)$p['text'], "\n.:"), 0, 70);
        $text = $p['text'] . "\n";
        return mail_build((string)$row['to_addr'], $subject, $text, fn(bool $banner): string =>
            '<!doctype html><html><body><pre style="font:14px/1.5 monospace;white-space:pre-wrap">' .
            htmlspecialchars($text, ENT_QUOTES | ENT_HTML5, 'UTF-8') . '</pre></body></html>');
    default:
        return null;
    }
    if ($bye) $b[] = ['p', $t['bye']];
    /* Matched by its address alone: the sender may not be the subscriber. */
    if (($row['kind'] === 'cancel_ack' || $row['kind'] === 'withdraw_ack') && !empty($p['matched']) && !($p['quote'] ?? true))
        $b[] = ['p', $f($row['kind'] === 'cancel_ack' ? 'cack_notyou' : 'wack_notyou')];
    $subject = nb($subject, $lang);
    return mail_build((string)$row['to_addr'], $subject, blocks_text($b, $t['seller'], $lang),
        fn(bool $banner): string => blocks_html($b, $lang, $subject, $t['seller'], $banner), $files);
}

function blocks_text(array $blocks, string $seller, string $lang): string {
    $out = [];
    $rule = str_repeat('━', 40);
    foreach ($blocks as $bl) {
        $out[] = match ($bl[0]) {
            'p', 'small' => preg_replace('/\[\[([^|\]]+)\|([^\]]+)\]\]/u', '$1 ($2)', $bl[1]),
            'rule' => '—',
            'box' => $rule . "\n" . implode("\n", $bl[1]) . "\n" . $rule,
            'btn' => $bl[1] . colon($lang) . $bl[2],
            'code' => $bl[1] . "\n" . code_shown($bl[2]),
        };
    }
    return implode("\n\n", $out) . "\n\n" . $seller . "\n";
}

/* The sign-in mail's frame (mail_html): the same card, colours and Outlook
   fixes, holding paragraphs, a framed box and a button. */
function blocks_html(array $blocks, string $lang, string $subject, string $seller, bool $banner): string {
    $e = fn(string $s): string => nl2br(htmlspecialchars($s, ENT_QUOTES | ENT_HTML5, 'UTF-8'), false);
    /* Copius's own words only: an address in them becomes a link (never in a
       box, which quotes what the reader typed). */
    $linked = fn(string $s): string => preg_replace('#(?<!href=")https?://[A-Za-z0-9./:_=\#-]+[A-Za-z0-9/=]#', '<a href="$0" style="color:#4F5B3F">$0</a>',
        preg_replace('/\[\[([^|\]]+)\|([^\]]+)\]\]/u', '<a href="$2" style="color:#6A6E5F">$1</a>', $e($s)));
    $serif = "font-family:Georgia,'Times New Roman',serif";
    $sans = 'font-family:Arial,Helvetica,sans-serif';
    $top = $banner
        ? '<tr><td style="padding:0"><img src="cid:banner@copius.fr" width="560" alt="Copius" ' .
          'style="display:block;width:100%;max-width:560px;height:auto;border:0;border-radius:8px 8px 0 0"></td></tr>'
        : '<tr><td style="padding:32px 32px 0;' . $serif . ';font-size:30px;letter-spacing:.12em;color:#1E211A">COPIUS</td></tr>';
    $rows = '';
    foreach ($blocks as $bl) {
        $rows .= match ($bl[0]) {
            'p' => '<p style="margin:0 0 16px">' . $linked($bl[1]) . '</p>',
            'rule' => '<hr style="margin:26px 0 18px;border:0;border-top:1px solid #E5E7DA">',
            'small' => '<p style="margin:0 0 16px;' . $sans . ';font-size:13px;line-height:1.5;color:#6A6E5F">' . $linked($bl[1]) . '</p>',
            'box' => '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 18px">' .
                '<tr><td style="padding:14px 18px;border:1px solid #CBD0BB;border-radius:6px;background:#F7F6F1;' . $sans .
                ';font-size:14px;line-height:1.6;color:#1E211A">' . implode('<br>', array_map($e, $bl[1])) . '</td></tr></table>',
            'code' => '<p style="margin:0 0 4px;' . $sans . ';font-size:13px;line-height:1.5;color:#6A6E5F">' . $e($bl[1]) . '</p>' .
                '<p style="margin:0 0 18px;font-size:26px;letter-spacing:.16em;color:#1E211A">' . $e(code_shown($bl[2])) . '</p>',
            'btn' => '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:4px 0 14px"><tr>' .
                '<td bgcolor="#4F5B3F" style="border-radius:6px;background:#4F5B3F;mso-padding-alt:13px 28px">' .
                '<a href="' . htmlspecialchars($bl[2], ENT_QUOTES | ENT_HTML5, 'UTF-8') . '" style="display:inline-block;padding:13px 28px;' .
                $sans . ';font-size:15px;font-weight:600;color:#FFFEFC;text-decoration:none;border-radius:6px">' . $e($bl[1]) . '</a></td></tr></table>',
        };
    }
    $l = htmlspecialchars($lang, ENT_QUOTES);
    return <<<HTML
<!doctype html>
<html lang="$l"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light"><title>{$e($subject)}</title></head>
<body style="margin:0;padding:0;background:#F7F6F1">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#F7F6F1"><tr><td align="center" style="padding:24px 12px">
<!--[if mso]><table role="presentation" width="560" align="center" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:560px;background:#FFFEFC;border:1px solid #E5E7DA;border-radius:8px">
$top
<tr><td style="padding:28px 32px 18px;$serif;font-size:16px;line-height:1.6;color:#1E211A">$rows</td></tr>
</table>
<!--[if mso]></td></tr></table><![endif]-->
<p style="margin:16px 0 0;max-width:560px;$sans;font-size:12px;line-height:1.5;color:#6A6E5F">{$e($seller)}</p>
</td></tr></table>
</body></html>
HTML;
}
