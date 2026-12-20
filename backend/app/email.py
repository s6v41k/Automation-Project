import logging
import smtplib
from collections.abc import Callable
from email.message import EmailMessage

from app.config import MAIL_FROM, PAYMENT_BENEFICIARY, PAYMENT_IBAN, SMTP_HOST, SMTP_PORT

logger = logging.getLogger(__name__)


def send_email(to: str, subject: str, body: str, attachments: list[tuple[str, bytes, str]] | None = None) -> None:
    """attachments: (filename, content, "maintype/subtype")."""
    msg = EmailMessage()
    msg["From"] = MAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    for filename, content, mime in attachments or []:
        maintype, _, subtype = mime.partition("/")
        msg.add_attachment(content, maintype=maintype, subtype=subtype, filename=filename)

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as smtp:
        smtp.send_message(msg)


# Every email goes out in English, Dutch and French at once, one after the other (like a parcel
# notification): we don't store a language per customer, and a Belgian customer base is mixed.
_HEADINGS = ("English", "Nederlands", "Français")
PLAN_NAMES = {
    "monthly": ("monthly", "maandelijks", "mensuel"),
    "yearly": ("yearly", "jaarlijks", "annuel"),
    "team": ("team", "team", "équipe"),
    "single": ("single", "eenmalig", "unique"),
}
LEVEL_NAMES = {
    "beginner": ("beginner", "beginners", "débutant"),
    "intermediate": ("intermediate", "gevorderden", "intermédiaire"),
    "advanced": ("advanced", "geavanceerden", "avancé"),
    "expert": ("expert", "experts", "expert"),
}


def plan_names(product: str) -> tuple[str, str, str]:
    return PLAN_NAMES.get(product, (product,) * 3)


def level_names(level: str) -> tuple[str, str, str]:
    return LEVEL_NAMES.get(level, (level,) * 3)


def send_multilingual(
    to: str,
    versions: list[tuple[str, str]],
    attachments: list[tuple[str, bytes, str]] | None = None,
) -> None:
    """versions: (subject, body) in English, Dutch and French. One email with all three."""
    subject = " / ".join(v[0] for v in versions)
    body = "\n\n".join(f"===== {name} =====\n\n{text.strip()}" for name, (_, text) in zip(_HEADINGS, versions, strict=True))
    send_email(to, subject, body + "\n", attachments=attachments)


def send_safely(send: Callable[..., None], *args) -> bool:
    """Run one of the send_*_email helpers, logging instead of raising if the
    mail server is down. For flows whose HTTP response is deliberately the same
    either way (registration, password reset), a 500 here would both lose the
    user's request and leak that something email-related went wrong."""
    try:
        send(*args)
    except (smtplib.SMTPException, OSError):
        logger.exception("Could not send email via %s", send.__name__)
        return False
    return True


def send_verification_email(to: str, token: str, frontend_url: str) -> None:
    link = f"{frontend_url}/verify-email?token={token}"
    send_multilingual(
        to,
        [
            (
                "Confirm your LoopCasts account",
                (f"Welcome to LoopCasts!\n\nConfirm your email address to activate your account:\n{link}\n\n"
                "This link expires in 24 hours. If you didn't create an account, you can ignore this email."),
            ),
            (
                "Bevestig uw LoopCasts-account",
                (f"Welkom bij LoopCasts!\n\nBevestig uw e-mailadres om uw account te activeren:\n{link}\n\n"
                "Deze link vervalt na 24 uur. Heeft u geen account aangemaakt, dan kunt u deze e-mail negeren."),
            ),
            (
                "Confirmez votre compte LoopCasts",
                (f"Bienvenue sur LoopCasts !\n\nConfirmez votre adresse e-mail pour activer votre compte :\n{link}\n\n"
                "Ce lien expire dans 24 heures. Si vous n'avez pas créé de compte, ignorez cet e-mail."),
            ),
        ],
    )


def send_account_exists_email(to: str, frontend_url: str) -> None:
    login, reset = f"{frontend_url}/login", f"{frontend_url}/forgot-password"
    send_multilingual(
        to,
        [
            (
                "You already have a LoopCasts account",
                ("Someone (hopefully you) tried to sign up for LoopCasts with this email address, "
                "but an account for it already exists.\n\n"
                f"Log in: {login}\nForgot your password? Reset it: {reset}\n\n"
                "If this wasn't you, you can ignore this email — nothing has changed on your account."),
            ),
            (
                "U heeft al een LoopCasts-account",
                ("Iemand (hopelijk u) probeerde zich bij LoopCasts te registreren met dit e-mailadres, "
                "maar er bestaat al een account voor.\n\n"
                f"Inloggen: {login}\nWachtwoord vergeten? Stel het opnieuw in: {reset}\n\n"
                "Was u dit niet, dan kunt u deze e-mail negeren — er is niets veranderd aan uw account."),
            ),
            (
                "Vous avez déjà un compte LoopCasts",
                ("Quelqu'un (vous, on l'espère) a essayé de s'inscrire sur LoopCasts avec cette adresse e-mail, "
                "mais un compte existe déjà.\n\n"
                f"Se connecter : {login}\nMot de passe oublié ? Réinitialisez-le : {reset}\n\n"
                "Si ce n'était pas vous, ignorez cet e-mail — rien n'a changé sur votre compte."),
            ),
        ],
    )


def send_password_reset_email(to: str, token: str, frontend_url: str) -> None:
    link = f"{frontend_url}/reset-password?token={token}"
    send_multilingual(
        to,
        [
            (
                "Reset your LoopCasts password",
                (f"Someone requested a password reset for this account.\n\nReset your password:\n{link}\n\n"
                "This link expires in 1 hour. If you didn't request this, you can ignore this email."),
            ),
            (
                "Stel uw LoopCasts-wachtwoord opnieuw in",
                (f"Iemand heeft gevraagd het wachtwoord van dit account opnieuw in te stellen.\n\nStel uw wachtwoord opnieuw in:\n{link}\n\n"
                "Deze link vervalt na 1 uur. Heeft u dit niet gevraagd, dan kunt u deze e-mail negeren."),
            ),
            (
                "Réinitialisez votre mot de passe LoopCasts",
                (f"Quelqu'un a demandé la réinitialisation du mot de passe de ce compte.\n\nRéinitialisez votre mot de passe :\n{link}\n\n"
                "Ce lien expire dans 1 heure. Si vous n'êtes pas à l'origine de cette demande, ignorez cet e-mail."),
            ),
        ],
    )


def send_password_changed_email(to: str) -> None:
    send_multilingual(
        to,
        [
            (
                "Your LoopCasts password was changed",
                ("Your password was just changed, and any other devices that were logged in have been "
                "logged out. If this wasn't you, reset your password immediately and contact support."),
            ),
            (
                "Uw LoopCasts-wachtwoord is gewijzigd",
                ("Uw wachtwoord is zonet gewijzigd en alle andere aangemelde apparaten zijn uitgelogd. "
                "Was u dit niet, stel dan meteen uw wachtwoord opnieuw in en neem contact op met support."),
            ),
            (
                "Votre mot de passe LoopCasts a été modifié",
                ("Votre mot de passe vient d'être modifié et les autres appareils connectés ont été déconnectés. "
                "Si ce n'était pas vous, réinitialisez immédiatement votre mot de passe et contactez le support."),
            ),
        ],
    )


def send_login_otp_email(to: str, code: str) -> None:
    send_multilingual(
        to,
        [
            (
                "Your LoopCasts login code",
                (f"Your one-time login code is: {code}\n\nIt expires in 10 minutes. "
                "If you didn't try to log in, change your password."),
            ),
            (
                "Uw LoopCasts-inlogcode",
                (f"Uw eenmalige inlogcode is: {code}\n\nDe code vervalt na 10 minuten. "
                "Probeerde u niet in te loggen, wijzig dan uw wachtwoord."),
            ),
            (
                "Votre code de connexion LoopCasts",
                (f"Votre code de connexion à usage unique est : {code}\n\nIl expire dans 10 minutes. "
                "Si vous n'avez pas essayé de vous connecter, changez votre mot de passe."),
            ),
        ],
    )


def send_account_removed_email(to: str) -> None:
    """The same erasure, but done by our team rather than asked for by the customer."""
    send_multilingual(
        to,
        [
            (
                "Your LoopCasts account was removed",
                ("Our team has removed your LoopCasts account and the personal data tied to it.\n\n"
                "Invoices and order records are kept for as long as accounting and tax law requires "
                "(see our Privacy Policy). If you think this was a mistake, contact us."),
            ),
            (
                "Uw LoopCasts-account is verwijderd door ons team",
                ("Ons team heeft uw LoopCasts-account en de persoonsgegevens die eraan gekoppeld waren, verwijderd.\n\n"
                "Facturen en bestelgegevens bewaren we zo lang als de boekhoud- en belastingwetgeving vereist "
                "(zie ons privacybeleid). Denkt u dat dit een vergissing is, neem dan contact met ons op."),
            ),
            (
                "Votre compte LoopCasts a été supprimé par notre équipe",
                ("Notre équipe a supprimé votre compte LoopCasts et les données personnelles qui y étaient liées.\n\n"
                "Les factures et les commandes sont conservées aussi longtemps que la loi comptable et fiscale l'exige "
                "(voir notre politique de confidentialité). Si vous pensez à une erreur, contactez-nous."),
            ),
        ],
    )


def send_account_deleted_email(to: str) -> None:
    send_multilingual(
        to,
        [
            (
                "Your LoopCasts account was deleted",
                ("Your LoopCasts account and the personal data tied to it have been deleted, as you "
                "requested.\n\n"
                "Invoices and order records are kept for as long as accounting and tax law requires "
                "(see our Privacy Policy). If you didn't ask for this, contact us right away."),
            ),
            (
                "Uw LoopCasts-account is verwijderd",
                ("Uw LoopCasts-account en de persoonsgegevens die eraan gekoppeld waren, zijn verwijderd, zoals "
                "u had gevraagd.\n\n"
                "Facturen en bestelgegevens bewaren we zo lang als de boekhoud- en belastingwetgeving vereist "
                "(zie ons privacybeleid). Hebt u dit niet gevraagd, neem dan meteen contact met ons op."),
            ),
            (
                "Votre compte LoopCasts a été supprimé",
                ("Votre compte LoopCasts et les données personnelles qui y étaient liées ont été supprimés, comme "
                "vous l'avez demandé.\n\n"
                "Les factures et les commandes sont conservées aussi longtemps que la loi comptable et fiscale l'exige "
                "(voir notre politique de confidentialité). Si vous n'êtes pas à l'origine de cette demande, contactez-nous immédiatement."),
            ),
        ],
    )


def send_referral_reward_email(to: str, days: int, new_end_date: str) -> None:
    send_multilingual(
        to,
        [
            (
                "A friend joined LoopCasts with your code",
                (f"A friend just paid for their first plan with your invite code, so we've added {days} days to your access.\n\n"
                f"Your plan now runs until {new_end_date}.\n\n"
                "Thanks for spreading the word. Your code and what it has earned are in your account."),
            ),
            (
                "Een vriend sloot zich aan bij LoopCasts met uw code",
                (f"Een vriend heeft zonet zijn eerste abonnement betaald met uw uitnodigingscode, dus we hebben {days} dagen aan uw toegang toegevoegd.\n\n"
                f"Uw abonnement loopt nu tot {new_end_date}.\n\n"
                "Bedankt voor het doorvertellen. Uw code en wat die opleverde vindt u in uw account."),
            ),
            (
                "Un ami a rejoint LoopCasts avec votre code",
                (f"Un ami vient de payer sa première formule avec votre code d'invitation : nous avons ajouté {days} jours à votre accès.\n\n"
                f"Votre formule court maintenant jusqu'au {new_end_date}.\n\n"
                "Merci d'avoir fait passer le mot. Votre code et ce qu'il a rapporté se trouvent dans votre compte."),
            ),
        ],
    )


def send_referral_reversed_email(to: str, days: int) -> None:
    send_multilingual(
        to,
        [
            (
                "Invite reward withdrawn",
                (f"The friend you invited was refunded in full, so the {days} days we added to your access have been taken back. "
                "Invite rewards only stay when the plan stays paid."),
            ),
            (
                "Uitnodigingsbonus ingetrokken",
                (f"De vriend die u uitnodigde, kreeg alles terugbetaald, dus de {days} dagen die we aan uw toegang toevoegden, zijn teruggenomen. "
                "Een uitnodigingsbonus blijft alleen bestaan zolang het abonnement betaald blijft."),
            ),
            (
                "Bonus de parrainage retirée",
                (f"L'ami que vous avez invité a été remboursé intégralement : les {days} jours ajoutés à votre accès ont donc été retirés. "
                "Un bonus de parrainage ne reste que tant que la formule reste payée."),
            ),
        ],
    )


def send_order_confirmation_email(
    to: str,
    invoice_number: str,
    product: str,
    amount: float,
    vat_amount: float,
    invoice_pdf: bytes | None = None,
) -> None:
    total = amount + vat_amount
    beneficiary = PAYMENT_BENEFICIARY or "LoopCasts BV"
    plan_en, plan_nl, plan_fr = plan_names(product)
    if PAYMENT_IBAN:
        pay_en = (
            f"Pay {total:.2f} EUR by bank transfer:\n  To: {beneficiary}\n  IBAN: {PAYMENT_IBAN}\n"
            f"  Reference: {invoice_number}  (please include it — it's how we match your payment)"
        )
        pay_nl = (
            f"Betaal {total:.2f} EUR via overschrijving:\n  Aan: {beneficiary}\n  IBAN: {PAYMENT_IBAN}\n"
            f"  Mededeling: {invoice_number}  (vermeld die altijd — zo koppelen we uw betaling)"
        )
        pay_fr = (
            f"Payez {total:.2f} EUR par virement :\n  À : {beneficiary}\n  IBAN : {PAYMENT_IBAN}\n"
            f"  Référence : {invoice_number}  (indiquez-la toujours — c'est ainsi que nous rapprochons votre paiement)"
        )
    else:
        pay_en = f"Pay {total:.2f} EUR by bank transfer, quoting {invoice_number} as the reference."
        pay_nl = f"Betaal {total:.2f} EUR via overschrijving met {invoice_number} als mededeling."
        pay_fr = f"Payez {total:.2f} EUR par virement en indiquant {invoice_number} comme référence."
    en_pdf = "\n\nThe invoice is attached as a PDF." if invoice_pdf else ""
    nl_pdf = "\n\nDe factuur zit als pdf in de bijlage." if invoice_pdf else ""
    fr_pdf = "\n\nLa facture est jointe en PDF." if invoice_pdf else ""
    send_multilingual(
        to,
        [
            (
                f"Your LoopCasts order ({invoice_number})",
                "Thanks for your order!\n\n"
                f"Plan: {plan_en}\nInvoice: {invoice_number}\n"
                f"Amount: {amount:.2f} + {vat_amount:.2f} VAT = {total:.2f} EUR\n\n{pay_en}\n\n"
                "Your plan activates once we've matched your payment (payments are processed daily). "
                "It does not renew automatically — we'll email you before it ends, and nothing is "
                "charged unless you place a new order.\n\n"
                "Ordered by mistake? You can cancel an unpaid order any time from your account." + en_pdf,
            ),
            (
                f"Uw LoopCasts-bestelling ({invoice_number})",
                "Bedankt voor uw bestelling!\n\n"
                f"Abonnement: {plan_nl}\nFactuur: {invoice_number}\n"
                f"Bedrag: {amount:.2f} + {vat_amount:.2f} btw = {total:.2f} EUR\n\n{pay_nl}\n\n"
                "Uw abonnement start zodra we uw betaling hebben gekoppeld (betalingen worden dagelijks verwerkt). "
                "Het wordt niet automatisch verlengd — we mailen u voordat het afloopt en er wordt niets "
                "afgeschreven tenzij u opnieuw bestelt.\n\n"
                "Per vergissing besteld? U kunt een onbetaalde bestelling altijd annuleren vanuit uw account." + nl_pdf,
            ),
            (
                f"Votre commande LoopCasts ({invoice_number})",
                "Merci pour votre commande !\n\n"
                f"Formule : {plan_fr}\nFacture : {invoice_number}\n"
                f"Montant : {amount:.2f} + {vat_amount:.2f} TVA = {total:.2f} EUR\n\n{pay_fr}\n\n"
                "Votre formule démarre dès que nous avons rapproché votre paiement (les paiements sont traités chaque jour). "
                "Elle ne se renouvelle pas automatiquement — nous vous écrirons avant la fin et rien n'est "
                "prélevé sans nouvelle commande de votre part.\n\n"
                "Commandé par erreur ? Vous pouvez annuler une commande impayée à tout moment depuis votre compte." + fr_pdf,
            ),
        ],
        attachments=[(f"invoice-{invoice_number}.pdf", invoice_pdf, "application/pdf")] if invoice_pdf else None,
    )


def send_certificate_email(to: str, course_title: str, code: str, verify_url: str, pdf: bytes | None) -> None:
    send_multilingual(
        to,
        [
            (
                f"Your LoopCasts certificate: {course_title}",
                f"Congratulations, you finished {course_title}!\n\n"
                + ("Your certificate is attached as a PDF. " if pdf else "You can download your certificate from your account. ")
                + "It also lives in your account under Certificates.\n\n"
                f"Anyone you share the code with can check it is genuine:\n  Code: {code}\n  {verify_url}",
            ),
            (
                f"Uw LoopCasts-certificaat: {course_title}",
                f"Gefeliciteerd, u hebt {course_title} afgerond!\n\n"
                + ("Uw certificaat zit als pdf in de bijlage. " if pdf else "U kunt uw certificaat downloaden vanuit uw account. ")
                + "Het staat ook in uw account onder Certificaten.\n\n"
                f"Wie u de code geeft, kan controleren of het echt is:\n  Code: {code}\n  {verify_url}",
            ),
            (
                f"Votre certificat LoopCasts : {course_title}",
                f"Félicitations, vous avez terminé {course_title} !\n\n"
                + ("Votre certificat est joint en PDF. " if pdf else "Vous pouvez télécharger votre certificat depuis votre compte. ")
                + "Il se trouve aussi dans votre compte, sous Certificats.\n\n"
                f"Toute personne à qui vous donnez le code peut vérifier son authenticité :\n  Code : {code}\n  {verify_url}",
            ),
        ],
        attachments=[(f"certificate-{code}.pdf", pdf, "application/pdf")] if pdf else None,
    )


def send_continue_course_email(
    to: str, course_title: str, completed: int, total: int, link: str, unsubscribe_url: str
) -> None:
    send_multilingual(
        to,
        [
            (
                f"Pick up where you left off: {course_title}",
                (f"You've done {completed} of {total} lessons of {course_title}. "
                f"The next one is waiting:\n\n{link}\n\n"
                "Your progress is saved, so it opens right where you stopped.\n\n"
                f"Don't want these? Stop reminder emails with one click:\n{unsubscribe_url}"),
            ),
            (
                f"Ga verder waar u gebleven was: {course_title}",
                (f"U hebt {completed} van de {total} lessen van {course_title} gedaan. "
                f"De volgende staat klaar:\n\n{link}\n\n"
                "Uw voortgang is bewaard, dus de les opent precies waar u stopte.\n\n"
                f"Liever niet? Stop de herinneringsmails met één klik:\n{unsubscribe_url}"),
            ),
            (
                f"Reprenez là où vous vous êtes arrêté : {course_title}",
                (f"Vous avez suivi {completed} leçons sur {total} de {course_title}. "
                f"La suivante vous attend :\n\n{link}\n\n"
                "Votre progression est enregistrée : la leçon s'ouvre là où vous vous êtes arrêté.\n\n"
                f"Vous ne voulez plus de ces e-mails ? Arrêtez les rappels en un clic :\n{unsubscribe_url}"),
            ),
        ],
    )


def send_refund_email(
    to: str, invoice_number: str, amount: float, by_card: bool, credit_note: bytes | None = None
) -> None:
    how_en = (
        "It goes back to the card you paid with; your bank usually shows it within 5 to 10 days."
        if by_card
        else "We'll send it back by bank transfer to the account it came from; reply to this email if that account has changed."
    )
    how_nl = (
        "Het gaat terug naar de kaart waarmee u betaalde; uw bank toont het meestal binnen 5 tot 10 dagen."
        if by_card
        else "We storten het terug via overschrijving naar de rekening waarvan het kwam; antwoord op deze e-mail als die rekening gewijzigd is."
    )
    how_fr = (
        "Il est recrédité sur la carte avec laquelle vous avez payé ; votre banque l'affiche généralement sous 5 à 10 jours."
        if by_card
        else "Nous le renvoyons par virement sur le compte d'origine ; répondez à cet e-mail si ce compte a changé."
    )
    send_multilingual(
        to,
        [
            (
                f"Your LoopCasts refund ({invoice_number})",
                f"We've refunded {amount:.2f} EUR of invoice {invoice_number}.\n\n{how_en}\n\n"
                "The access that order gave you has ended. Your account and your progress are kept, "
                "and you can place a new order any time."
                + ("\n\nThe credit note is attached as a PDF." if credit_note else ""),
            ),
            (
                f"Uw LoopCasts-terugbetaling ({invoice_number})",
                f"We hebben {amount:.2f} EUR van factuur {invoice_number} terugbetaald.\n\n{how_nl}\n\n"
                "De toegang die die bestelling gaf, is beëindigd. Uw account en voortgang blijven bewaard "
                "en u kunt op elk moment opnieuw bestellen."
                + ("\n\nDe creditnota zit als pdf in de bijlage." if credit_note else ""),
            ),
            (
                f"Votre remboursement LoopCasts ({invoice_number})",
                f"Nous avons remboursé {amount:.2f} EUR de la facture {invoice_number}.\n\n{how_fr}\n\n"
                "L'accès donné par cette commande a pris fin. Votre compte et votre progression sont conservés "
                "et vous pouvez repasser commande à tout moment."
                + ("\n\nLa note de crédit est jointe en PDF." if credit_note else ""),
            ),
        ],
        attachments=[(f"credit-note-CN-{invoice_number}.pdf", credit_note, "application/pdf")] if credit_note else None,
    )


def send_new_course_email(
    to: str, title: str, level: str, minutes: int, link: str, unsubscribe_url: str
) -> None:
    hours, rest = divmod(minutes, 60)
    length = f"{hours}h {rest:02d}m" if hours else f"{rest} min"
    lvl_en, lvl_nl, lvl_fr = level_names(level)
    send_multilingual(
        to,
        [
            (
                f"New on LoopCasts: {title}",
                (f"A new {lvl_en} course just went live: {title} ({length}).\n\n"
                f"Have a look: {link}\n\nIt's included in every plan.\n\n"
                f"You get this because you asked for new-course emails. Stop them with one click:\n{unsubscribe_url}"),
            ),
            (
                f"Nieuw op LoopCasts: {title}",
                (f"Er is net een nieuwe cursus voor {lvl_nl} verschenen: {title} ({length}).\n\n"
                f"Bekijk hem hier: {link}\n\nHij zit in elk abonnement.\n\n"
                f"U ontvangt dit omdat u om mails over nieuwe cursussen vroeg. Stop ze met één klik:\n{unsubscribe_url}"),
            ),
            (
                f"Nouveau sur LoopCasts : {title}",
                (f"Un nouveau cours de niveau {lvl_fr} vient d'être publié : {title} ({length}).\n\n"
                f"Découvrez-le : {link}\n\nIl est inclus dans toutes les formules.\n\n"
                f"Vous recevez ceci car vous avez demandé les e-mails sur les nouveaux cours. Arrêtez-les en un clic :\n{unsubscribe_url}"),
            ),
        ],
    )


def send_team_invite_email(to: str, owner_email: str, link: str, days_valid: int) -> None:
    send_multilingual(
        to,
        [
            (
                f"{owner_email} invited you to their LoopCasts team",
                (f"{owner_email} has a LoopCasts team licence and invited you to join it.\n\n"
                "Accepting gives you access to all courses for as long as their plan runs. "
                "Sign in (or create an account) with this email address, then open:\n\n"
                f"{link}\n\n"
                f"The invitation is valid for {days_valid} days and only works for {to}.\n"
                "If you don't know this person, ignore this email: nothing happens unless you accept."),
            ),
            (
                f"{owner_email} nodigt u uit voor hun LoopCasts-team",
                (f"{owner_email} heeft een LoopCasts-teamlicentie en nodigde u uit om erbij te komen.\n\n"
                "Als u accepteert, krijgt u toegang tot alle cursussen zolang hun abonnement loopt. "
                "Log in (of maak een account aan) met dit e-mailadres en open dan:\n\n"
                f"{link}\n\n"
                f"De uitnodiging is {days_valid} dagen geldig en werkt alleen voor {to}.\n"
                "Kent u deze persoon niet, negeer dan deze e-mail: er gebeurt niets tenzij u accepteert."),
            ),
            (
                f"{owner_email} vous invite dans son équipe LoopCasts",
                (f"{owner_email} possède une licence d'équipe LoopCasts et vous invite à la rejoindre.\n\n"
                "En acceptant, vous accédez à tous les cours tant que sa formule est en cours. "
                "Connectez-vous (ou créez un compte) avec cette adresse e-mail, puis ouvrez :\n\n"
                f"{link}\n\n"
                f"L'invitation est valable {days_valid} jours et ne fonctionne que pour {to}.\n"
                "Si vous ne connaissez pas cette personne, ignorez cet e-mail : rien ne se passe tant que vous n'acceptez pas."),
            ),
        ],
    )
