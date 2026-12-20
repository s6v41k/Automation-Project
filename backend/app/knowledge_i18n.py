"""Dutch and French versions of the FAQ in app/knowledge.py.

The English entries there are the source of truth (ids, order, links, numbers from the config). Here is
only the wording: {placeholders} are filled with the same config values, so a price or a number of days
can't differ between languages. The UI words used (My account, Purchase history...) are the ones of the
Dutch and French interface (frontend/src/i18n).
"""

LANGUAGES = ("nl", "fr")

# How a plan's period is written inside the "prices" answer.
PERIOD = {
    "nl": {"days": "{n} dagen toegang", "once": "eenmalige aankoop"},
    "fr": {"days": "{n} jours d'accès", "once": "achat unique"},
}
PLAN_NAME = {
    "nl": {"monthly": "Maandelijks", "yearly": "Jaarlijks", "single": "Eenmalig", "team": "Team"},
    "fr": {"monthly": "Mensuelle", "yearly": "Annuelle", "single": "Unique", "team": "Équipe"},
}
INCLUDING_VAT = {
    "nl": "EUR {total} inclusief btw (EUR {net} + btw), {period}",
    "fr": "EUR {total} TVA comprise (EUR {net} + TVA), {period}",
}

TOPICS = {
    "nl": {
        "Ordering": "Bestellen",
        "Plans": "Abonnementen",
        "Refunds": "Terugbetalingen",
        "Account": "Account",
        "Courses": "Cursussen",
        "Privacy": "Privacy",
        "Support": "Hulp",
    },
    "fr": {
        "Ordering": "Commander",
        "Plans": "Formules",
        "Refunds": "Remboursements",
        "Account": "Compte",
        "Courses": "Cours",
        "Privacy": "Confidentialité",
        "Support": "Assistance",
    },
}

TEXT = {
    "nl": {
        "how-to-order": (
            "Hoe bestel ik een abonnement?",
            ("Log in, open Mijn account en kies een abonnement. U controleert de prijs en vinkt het vakje voor "
            "toestemming aan, daarna plaatst u de bestelling. Wij maken een factuur en mailen u de gegevens voor de "
            "bankoverschrijving. Er wordt niets automatisch afgeschreven."),
        ),
        "prices": (
            "Hoeveel kosten de abonnementen?",
            ("{plans}. De prijzen zijn inclusief {vat}% btw en er zijn geen extra kosten. Elk abonnement geeft toegang "
            "tot alle cursussen."),
        ),
        "how-to-pay": (
            "Hoe betaal ik?",
            ("Per bankoverschrijving. Gebruik het factuurnummer uit uw bestelmail als betalingsmededeling: aan de hand "
            "daarvan koppelen wij betalingen aan facturen. Betalen met de kaart kan momenteel niet."),
        ),
        "when-access-starts": (
            "Wanneer begint mijn toegang na betaling?",
            ("Zodra wij uw betaling hebben gekoppeld. Betalingen worden dagelijks verwerkt, dus meestal duurt het "
            "hooguit één werkdag nadat het geld bij ons is aangekomen. Het kan langer duren als een betaling "
            "onduidelijk is en wij u iets moeten vragen."),
        ),
        "cancel-order": (
            "Kan ik een bestelling annuleren?",
            ("Een bestelling die u nog niet hebt betaald, kunt u op elk moment annuleren onder Aankoopgeschiedenis in "
            "uw account. Dat kost niets. Voor een betaalde bestelling leest u de vraag over terugbetaling hieronder."),
        ),
        "auto-renewal": (
            "Verlengen abonnementen automatisch?",
            ("Nee. Een abonnement eindigt op de einddatum en wij rekenen u nooit een nieuwe periode aan, tenzij u een "
            "nieuwe bestelling plaatst. Kort voor het einde sturen wij een herinnering; die kunt u in uw account "
            "uitschakelen."),
        ),
        "plan-ends": (
            "Wat gebeurt er als mijn abonnement afloopt?",
            ("De toegang blijft nog {grace} dagen aan (respijtperiode) en wordt daarna uitgeschakeld. Uw account en "
            "gegevens blijven bestaan tot u ze verwijdert, en u kunt op elk moment opnieuw bestellen."),
        ),
        "team-licence": (
            "Wie valt onder een teamlicentie?",
            ("Een teamlicentie geldt voor {seats} personen: degene die ze koopt en maximaal {colleagues} collega's. "
            "De koper nodigt collega's per e-mail uit in het onderdeel Team op de accountpagina en kan hen op elk "
            "moment wisselen. Iedereen heeft toegang zolang het teamabonnement loopt, en verlengen geldt voor alle "
            "plaatsen. Een individueel abonnement is voor één persoon: deel uw login alstublieft niet."),
        ),
        "refund": (
            "Kan ik een terugbetaling krijgen?",
            ("Consumenten kunnen binnen {withdrawal} dagen zonder opgave van reden afstand doen van een betaalde "
            "bestelling: mail {email} met uw factuurnummer. Bij abonnementen met een looptijd wordt de "
            "terugbetaling, als de toegang al is begonnen, evenredig verminderd met de gebruikte dagen. Bij "
            "eenmalige aankopen vervalt het recht zodra de toegang is begonnen. U krijgt het volledige bedrag terug, "
            "inclusief btw, als u dubbel of een verkeerd bedrag hebt betaald, of als wij u de betaalde toegang niet "
            "konden geven. Terugbetalingen gaan per bankoverschrijving terug. Het terugbetalingsbeleid heeft de "
            "details."),
        ),
        "login-code": (
            "Ik heb mijn inlogcode niet ontvangen",
            ("Voor elke login is een eenmalige code nodig die wij u mailen. Kijk in uw spammap en gebruik daarna Code "
            "opnieuw versturen op de inlogpagina. Een code is enkele minuten geldig."),
        ),
        "forgot-password": (
            "Ik ben mijn wachtwoord vergeten",
            ("Gebruik Wachtwoord vergeten op de inlogpagina. Wij mailen u een resetlink die een uur geldig is. Als u "
            "uw wachtwoord reset, wordt u overal elders afgemeld."),
        ),
        "verify-email": (
            "Ik heb de mail om mijn adres te bevestigen niet ontvangen",
            ("Kijk in uw spammap. Staat de mail daar niet, probeer dan in te loggen: de pagina biedt dan Verificatiemail "
            "opnieuw versturen aan."),
        ),
        "watching": (
            "Waarom kan ik een les niet bekijken?",
            ("Video's vragen een actief abonnement: de cursusinhoud is voor iedereen zichtbaar, de video's niet. "
            "Controleer in Mijn account of uw abonnement actief is en wanneer het eindigt. Is het actief en wil een "
            "video toch niet afspelen, probeer dan een andere browser en neem contact op met de hulpdienst."),
        ),
        "downloads": (
            "Kan ik de video's downloaden?",
            ("Nee. De licentie is bedoeld om de cursussen zelf te bekijken zolang uw abonnement actief is; kopiëren, "
            "downloaden, opnieuw uploaden of delen is niet toegestaan."),
        ),
        "your-data": (
            "Hoe download of verwijder ik mijn gegevens?",
            ("In Mijn account, onder Uw gegevens en privacy: download alles wat wij over u bewaren als bestand, of "
            "verwijder uw account (u bevestigt met uw wachtwoord). Facturen blijven bewaard, losgekoppeld van uw "
            "account, omdat de boekhoudwetgeving dat vereist."),
        ),
        "contact": (
            "Hoe bereik ik een medewerker?",
            "Gebruik het contactformulier op de pagina Hulp, of mail {email}. Wij antwoorden per e-mail.",
        ),
    },
    "fr": {
        "how-to-order": (
            "Comment commander une formule ?",
            ("Connectez-vous, ouvrez Mon compte et choisissez une formule. Vous vérifiez le prix et cochez la case de "
            "consentement, puis vous passez la commande. Nous créons une facture et vous envoyons par e-mail les "
            "coordonnées pour le virement bancaire. Rien n'est débité automatiquement."),
        ),
        "prices": (
            "Combien coûtent les formules ?",
            ("{plans}. Les prix incluent {vat} % de TVA et il n'y a pas de frais supplémentaires. Chaque formule "
            "donne accès à tous les cours."),
        ),
        "how-to-pay": (
            "Comment payer ?",
            ("Par virement bancaire. Utilisez le numéro de facture de votre e-mail de commande comme communication : "
            "c'est grâce à lui que nous associons les paiements aux factures. Nous n'acceptons pas les paiements par "
            "carte pour le moment."),
        ),
        "when-access-starts": (
            "Quand mon accès commence-t-il après le paiement ?",
            ("Dès que nous avons associé votre paiement. Les paiements sont traités chaque jour : cela prend donc "
            "généralement au plus un jour ouvrable après l'arrivée de l'argent chez nous, et plus longtemps si un "
            "paiement n'est pas clair et que nous devons vous poser une question."),
        ),
        "cancel-order": (
            "Puis-je annuler une commande ?",
            ("Une commande que vous n'avez pas payée peut être annulée à tout moment dans la section Historique "
            "d'achats de votre compte. C'est gratuit. Pour une commande payée, voyez la question sur le "
            "remboursement ci-dessous."),
        ),
        "auto-renewal": (
            "Les formules se renouvellent-elles automatiquement ?",
            ("Non. Une formule prend fin à sa date d'échéance et nous ne vous facturons jamais une nouvelle période "
            "sans nouvelle commande de votre part. Nous envoyons un rappel peu avant la fin ; vous pouvez le "
            "désactiver dans votre compte."),
        ),
        "plan-ends": (
            "Que se passe-t-il quand ma formule se termine ?",
            ("L'accès reste actif pendant une période de grâce de {grace} jours, puis il est coupé. Votre compte et "
            "vos données restent jusqu'à ce que vous les supprimiez, et vous pouvez commander à nouveau à tout "
            "moment."),
        ),
        "team-licence": (
            "Qui est couvert par une licence d'équipe ?",
            ("Une licence d'équipe couvre {seats} personnes : celle qui l'achète et jusqu'à {colleagues} collègues. "
            "L'acheteur invite ses collègues par e-mail depuis la section Équipe de sa page de compte et peut les "
            "remplacer à tout moment. Tout le monde a accès tant que la formule d'équipe est active, et son "
            "renouvellement renouvelle toutes les places. Une formule individuelle est pour une seule personne : "
            "merci de ne pas partager votre identifiant."),
        ),
        "refund": (
            "Puis-je être remboursé ?",
            ("Les consommateurs peuvent se rétracter d'une commande payée dans un délai de {withdrawal} jours sans "
            "donner de motif : écrivez à {email} avec votre numéro de facture. Pour les formules avec une durée, si "
            "l'accès a déjà commencé, le remboursement est réduit proportionnellement aux jours utilisés. Pour les "
            "achats uniques, le droit prend fin dès que l'accès a commencé. Vous êtes remboursé intégralement, TVA "
            "comprise, si vous avez payé deux fois ou un mauvais montant, ou si nous n'avons pas pu vous donner "
            "l'accès payé. Les remboursements se font par virement bancaire. La politique de remboursement donne "
            "les détails."),
        ),
        "login-code": (
            "Je n'ai pas reçu mon code de connexion",
            ("Chaque connexion demande un code à usage unique que nous vous envoyons par e-mail. Vérifiez vos "
            "courriers indésirables, puis utilisez Renvoyer le code sur la page de connexion. Un code est valable "
            "quelques minutes."),
        ),
        "forgot-password": (
            "J'ai oublié mon mot de passe",
            ("Utilisez Mot de passe oublié sur la page de connexion. Nous vous envoyons un lien de réinitialisation "
            "valable une heure. Réinitialiser votre mot de passe vous déconnecte partout ailleurs."),
        ),
        "verify-email": (
            "Je n'ai pas reçu l'e-mail de confirmation de mon adresse",
            ("Vérifiez vos courriers indésirables. S'il n'y est pas, essayez de vous connecter : la page propose alors "
            "Renvoyer l'e-mail de vérification."),
        ),
        "watching": (
            "Pourquoi ne puis-je pas regarder une leçon ?",
            ("Les vidéos demandent une formule active : le plan du cours est ouvert à tous, les vidéos non. "
            "Vérifiez dans Mon compte si votre formule est active et quand elle se termine. Si elle est active et "
            "qu'une vidéo ne se lance pas, essayez un autre navigateur et contactez l'assistance."),
        ),
        "downloads": (
            "Puis-je télécharger les vidéos ?",
            ("Non. La licence permet de regarder les cours soi-même tant que la formule est active ; les copier, "
            "les télécharger, les republier ou les partager n'est pas autorisé."),
        ),
        "your-data": (
            "Comment télécharger ou supprimer mes données ?",
            ("Dans Mon compte, sous Vos données et confidentialité : téléchargez tout ce que nous détenons sur vous "
            "sous forme de fichier, ou supprimez votre compte (vous confirmez avec votre mot de passe). Les "
            "factures sont conservées, détachées de votre compte, car la loi comptable l'exige."),
        ),
        "contact": (
            "Comment joindre une personne ?",
            "Utilisez le formulaire de contact de la page Aide, ou écrivez à {email}. Nous répondons par e-mail.",
        ),
    },
}
