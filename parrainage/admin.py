import csv
import io

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ActionForm
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.utils.html import format_html

from .identifiants import creer_comptes, exporter_csv, generer_mot_de_passe
from .models import (
    Etudiant, ReponseQuestionnaire, DemandeForcage, ParametreEvenement
)


class ImporterCsvActionForm(ActionForm):
    """Formulaire d'action contenant le champ pour uploader la liste blanche."""
    csv_liste_blanche = forms.FileField(
        label="Fichier CSV (liste blanche)",
        required=False,
    )


# ============================================================
# Actions personnalisées : import CSV de la liste blanche
# ============================================================

def importer_liste_blanche(modeladmin, request, queryset):
    """Importe un CSV (nom,prenom,niveau,sexe) : la liste des participants.

    Le sexe est déduit du prénom s'il n'est pas fourni. Les adresses e-mail
    ne sont plus utilisées : l'identifiant est la clé de connexion.
    """
    csv_file = request.FILES.get('csv_liste_blanche')
    if not csv_file:
        messages.error(request, "Veuillez choisir un fichier CSV.")
        return

    data = csv_file.read().decode('utf-8-sig')
    lecteur = csv.DictReader(io.StringIO(data), delimiter=choisir_separateur(data))

    crees, ignores, erreurs = 0, 0, []
    for ligne in lecteur:
        ligne = {k.strip().lower(): (v or '').strip()
                 for k, v in ligne.items() if k}
        nom = ligne.get('nom', '').upper()
        prenom = ligne.get('prenom', '')
        niveau = ligne.get('niveau', '').upper()
        sexe = ligne.get('sexe', '').upper()
        groupe = ligne.get('groupe', niveau)

        if not nom or not prenom:
            erreurs.append(f"Ligne incomplète : nom={nom!r}, prenom={prenom!r}")
            continue
        if niveau not in ['L1', 'L3']:
            erreurs.append(f"Niveau invalide pour {nom} {prenom} : {niveau!r}")
            continue

        # Adresse technique interne : l'e-mail n'est plus une clé d'accès.
        email = f"{slug(prenom)}.{slug(nom)}@participants.local"
        if Etudiant.objects.filter(email=email).exists():
            ignores += 1
            continue

        # Le sexe n'est plus déduit : l'étudiant le déclarera à sa connexion.
        # Une colonne « sexe » dans le CSV reste acceptée si l'équipe la connaît.
        if sexe not in ['F', 'G']:
            sexe = ''
        Etudiant.objects.create(
            nom=nom, prenom=prenom, email=email, niveau=niveau,
            groupe=groupe, sexe=sexe, sexe_deduit=False,
        )
        crees += 1

    msg = f"{crees} étudiant(s) importé(s)"
    if ignores:
        msg += f", {ignores} déjà présent(s)"
    if erreurs:
        msg += f", {len(erreurs)} erreur(s) : {erreurs[:3]}"
    messages.success(request, msg + ".")


def choisir_separateur(texte):
    """Devine le séparateur du CSV (virgule ou point-virgule)."""
    premiere = texte.splitlines()[0] if texte else ''
    return ';' if premiere.count(';') > premiere.count(',') else ','


def slug(texte):
    """Minuscule sans accent ni caractère spécial."""
    import unicodedata
    decompose = unicodedata.normalize('NFD', str(texte or ''))
    sans_accent = ''.join(c for c in decompose if unicodedata.category(c) != 'Mn')
    return ''.join(c for c in sans_accent.lower() if c.isalnum())


importer_liste_blanche.short_description = "Importer une liste d'étudiants (CSV)"


# ============================================================
# Actions : identifiants
# ============================================================

def generer_et_exporter_identifiants(modeladmin, request, queryset):
    """Crée les identifiants manquants **et** télécharge le CSV.

    Les comptes déjà existants sont conservés tels quels (leur mot de passe
    reste inchangé, donc non affichable) ; les nouveaux reçoivent un mot de
    passe, présent dans le fichier.

    Pour obtenir un fichier avec **tous** les mots de passe, utilisez plutôt
    « Régénérer les mots de passe et exporter ».
    """
    resultats = creer_comptes(list(queryset), reinitialiser=False)
    nouveaux = sum(1 for r in resultats if r['mot_de_passe'])
    if nouveaux:
        messages.success(request, f"{nouveaux} nouveau(x) compte(s) créé(s).")
    else:
        messages.info(
            request,
            "Aucun nouveau compte : les mots de passe existants ne peuvent "
            "pas être réaffichés. Utilisez « Régénérer les mots de passe et "
            "exporter » pour obtenir un fichier complet."
        )

    reponse = HttpResponse(exporter_csv(resultats),
                           content_type='text/csv; charset=utf-8')
    reponse['Content-Disposition'] = 'attachment; filename="identifiants.csv"'
    return reponse


generer_et_exporter_identifiants.short_description = (
    "Générer les identifiants et exporter (CSV)")


def regenerer_et_exporter_identifiants(modeladmin, request, queryset):
    """Attribue de nouveaux mots de passe **et** télécharge le CSV complet.

    C'est la seule façon d'obtenir un fichier où **toutes** les lignes
    portent un mot de passe : Django n'enregistre qu'une empreinte, donc un
    mot de passe existant ne peut jamais être réaffiché.

    ⚠️ Les mots de passe précédents de ces comptes deviennent invalides.
    """
    resultats = creer_comptes(list(queryset), reinitialiser=True)
    messages.success(
        request,
        f"{len(resultats)} mot(s) de passe régénéré(s). "
        "Les anciens ne fonctionnent plus."
    )

    reponse = HttpResponse(exporter_csv(resultats),
                           content_type='text/csv; charset=utf-8')
    reponse['Content-Disposition'] = 'attachment; filename="identifiants.csv"'
    return reponse


regenerer_et_exporter_identifiants.short_description = (
    "Régénérer les mots de passe ET exporter (CSV)")


# ============================================================
# Actions : changements de phase
# ============================================================

def passer_en_verrouillage(modeladmin, request, queryset):
    for p in queryset:
        p.phase_actuelle = ParametreEvenement.Phase.VERROUILLE
        p.save()
    messages.success(request, "Phase passée en « Verrouillage ».")
passer_en_verrouillage.short_description = "Passer en phase Verrouillage"


def passer_en_teasing(modeladmin, request, queryset):
    for p in queryset:
        p.phase_actuelle = ParametreEvenement.Phase.TEASING
        p.save()
    messages.success(request, "Phase passée en « Teasing ».")
passer_en_teasing.short_description = "Passer en phase Teasing"


def declencher_revelation(modeladmin, request, queryset):
    """Bouton « FORCER LA RÉVÉLATION » : montre tous les binômes."""
    for p in queryset:
        p.phase_actuelle = ParametreEvenement.Phase.REVELATION
        p.revelation_declenchee_manuellement = True
        p.save()
    messages.success(request, "Révélation déclenchée : tous les matchs sont visibles.")
declencher_revelation.short_description = "FORCER LA RÉVÉLATION (affiche les binômes)"


# ============================================================
# Admin Etudiant
# ============================================================

@admin.register(Etudiant)
class EtudiantAdmin(admin.ModelAdmin):
    """Gestion des étudiants : liste, sexe à vérifier, identifiants."""

    action_form = ImporterCsvActionForm
    list_display = ('nom', 'prenom', 'identifiant', 'niveau', 'groupe',
                    'sexe_affiche', 'a_valide_questionnaire', 'a_un_compte')
    list_filter = ('niveau', 'groupe', 'sexe', 'sexe_deduit',
                   'a_valide_questionnaire', 'est_eligible')
    search_fields = ('nom', 'prenom', 'identifiant', 'email')
    actions = [importer_liste_blanche, generer_et_exporter_identifiants,
               regenerer_et_exporter_identifiants]
    list_per_page = 50

    fieldsets = (
        ('Identité', {'fields': ('nom', 'prenom', 'niveau', 'groupe', 'photo')}),
        ('Sexe', {
            'fields': ('sexe', 'sexe_deduit'),
            'description': "Le sexe déduit automatiquement est à confirmer. "
                           "Décochez « Sexe déduit » après vérification.",
        }),
        ('Connexion', {'fields': ('identifiant', 'user', 'email')}),
        ('État', {'fields': ('a_valide_questionnaire', 'est_eligible')}),
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ('date_inscription',)
        return ()

    @admin.display(description="Sexe", ordering='sexe')
    def sexe_affiche(self, obj):
        if not obj.sexe:
            return format_html('<span style="color:#b00;">à renseigner</span>')
        libelle = obj.get_sexe_display()
        if obj.sexe_deduit:
            return format_html('{} <em style="color:#888;">(déduit)</em>', libelle)
        return libelle

    @admin.display(boolean=True, description="Compte créé")
    def a_un_compte(self, obj):
        return bool(obj.user_id and obj.identifiant)


# ============================================================
# Admin des réponses : voir ce que chacun a répondu
# ============================================================

def _valeur_lisible(questionnaire, question):
    """Rend lisible la réponse à une question, pour l'export et l'aperçu."""
    from parrainage.questions import libelle_option

    v = questionnaire.valeur(question.code)
    if v in (None, '', []):
        return ''
    if question.type == 'multi':
        return ' | '.join(
            libelle_option(question.code, x, questionnaire.etudiant.niveau)
            for x in questionnaire.multi(question.code)
        )
    if question.type == 'choix':
        return libelle_option(question.code, v, questionnaire.etudiant.niveau)
    if question.type == 'echelle':
        return f"{v}/10"
    return str(v)


def exporter_reponses(modeladmin, request, queryset):
    """Télécharge les réponses des étudiants sélectionnés (CSV)."""
    from parrainage.questions import QUESTIONS

    # Une colonne par question, dans l'ordre du catalogue (q21 dédoublonnée :
    # la version L1 et la version L3 partagent la même colonne).
    colonnes, vus = [], set()
    for q in QUESTIONS:
        if q.code in vus:
            continue
        vus.add(q.code)
        colonnes.append(q)

    tampon = io.StringIO()
    ecrivain = csv.writer(tampon, delimiter=';')
    entete = ['Nom', 'Prenoms', 'Niveau', 'Groupe', 'Identifiant', 'Depot']
    entete += [q.code.upper() for q in colonnes]
    ecrivain.writerow(entete)

    for questionnaire in queryset.select_related('etudiant'):
        e = questionnaire.etudiant
        ligne = [e.nom, e.prenom, e.niveau, e.groupe or '', e.identifiant or '',
                 questionnaire.date_soumission.strftime('%d/%m/%Y %H:%M')
                 if questionnaire.date_soumission else '']
        ligne += [_valeur_lisible(questionnaire, q) for q in colonnes]
        ecrivain.writerow(ligne)

    # Une seconde ligne d'en-tête donne le texte de chaque question.
    reponse = HttpResponse('\ufeff' + tampon.getvalue(),
                           content_type='text/csv; charset=utf-8')
    reponse['Content-Disposition'] = 'attachment; filename="reponses_questionnaires.csv"'
    return reponse


exporter_reponses.short_description = "Exporter les réponses (CSV)"


def exporter_fiches_profil(modeladmin, request, queryset):
    """Exporte des fiches profil détaillées, question par question (CSV).

    Pratique pour arbitrer à la main entre deux candidats de score égal :
    on lit les réponses libres et les deal-breakers.
    """
    tampon = io.StringIO()
    ecrivain = csv.writer(tampon, delimiter=';')

    for questionnaire in queryset.select_related('etudiant'):
        e = questionnaire.etudiant
        ecrivain.writerow([f"FICHE — {e.nom} {e.prenom} ({e.niveau}"
                           f"{' / ' + e.groupe if e.groupe else ''})"])
        ecrivain.writerow(["Identifiant", e.identifiant or '—'])
        ecrivain.writerow([])
        for question, rendu in questionnaire.reponses_lisibles():
            ecrivain.writerow([question.section, question.texte, rendu])
        ecrivain.writerow([])
        ecrivain.writerow([])

    reponse = HttpResponse('\ufeff' + tampon.getvalue(),
                           content_type='text/csv; charset=utf-8')
    reponse['Content-Disposition'] = 'attachment; filename="fiches_profil.csv"'
    return reponse


exporter_fiches_profil.short_description = "Exporter les fiches profil détaillées (CSV)"


@admin.register(ReponseQuestionnaire)
class ReponseQuestionnaireAdmin(admin.ModelAdmin):
    """Consultation des réponses de chaque étudiant.

    Les réponses sont en lecture seule : elles appartiennent aux étudiants.
    """

    list_display = ('etudiant_nom', 'niveau_affiche', 'depot', 'apercu_reponses')
    list_filter = ('etudiant__niveau', 'etudiant__groupe')
    search_fields = ('etudiant__nom', 'etudiant__prenom', 'etudiant__identifiant')
    list_select_related = ('etudiant',)
    list_per_page = 50
    actions = [exporter_reponses, exporter_fiches_profil]

    def get_readonly_fields(self, request, obj=None):
        return ('etudiant', 'donnees', 'date_soumission')

    def has_add_permission(self, request):
        # Les réponses sont saisies par les étudiants, pas par l'équipe.
        return False

    def has_delete_permission(self, request, obj=None):
        return True

    @admin.display(description="Étudiant", ordering='etudiant__nom')
    def etudiant_nom(self, obj):
        return f"{obj.etudiant.nom} {obj.etudiant.prenom}"

    @admin.display(description="Niveau", ordering='etudiant__niveau')
    def niveau_affiche(self, obj):
        return obj.etudiant.niveau

    @admin.display(description="Déposé le", ordering='date_soumission')
    def depot(self, obj):
        return obj.date_soumission

    @admin.display(description="Réponses libres (contexte)")
    def apercu_reponses(self, obj):
        """Les réponses libres, les plus utiles pour arbitrer un binôme."""
        morceaux = []
        for code in ('q21', 'q23'):
            texte = obj.texte(code)
            if texte:
                morceaux.append(texte)
        return ' · '.join(morceaux)[:140] if morceaux else '—'


# ============================================================
# Admin des associations — l'équipe décide des binômes prioritaires
# ============================================================

@admin.register(DemandeForcage)
class DemandeForcageAdmin(admin.ModelAdmin):
    """Association prioritaire entre un L3 et un L1, décidée par l'équipe.

    C'est le SEUL endroit où l'on décide qu'un binôme doit être formé
    d'office. Le site public n'en montre rien : le binôme s'affiche
    simplement avec un score de 100/100.

    Pour créer une association :
      1. « Ajouter une demande »
      2. choisir le L3 puis le L1
      3. laisser le statut sur « Acceptée »
    """

    list_display = ('demandeur', 'cible', 'statut', 'date_demande',
                    'est_affiche_comme_force')
    list_filter = ('statut', 'demandeur__groupe')
    search_fields = ('demandeur__nom', 'demandeur__prenom',
                     'demandeur__identifiant',
                     'cible__nom', 'cible__prenom', 'cible__identifiant')
    readonly_fields = ('date_demande',)
    list_select_related = ('demandeur', 'cible')
    list_per_page = 50

    fieldsets = (
        ('Binôme', {
            'fields': ('demandeur', 'cible'),
            'description': "Choisissez le parrain/marraine (L3) puis le "
                           "filleul/filleule (L1). Le binôme sera formé "
                           "d'office et affiché 100/100.",
        }),
        ('Décision', {'fields': ('statut', 'date_demande')}),
    )

    def get_changeform_initial_data(self, request):
        # Par défaut on crée une association active.
        return {'statut': DemandeForcage.Statut.ACCEPTE}

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # On ne propose que des L3 comme parrains et des L1 comme filleuls.
        if db_field.name == 'demandeur':
            kwargs['queryset'] = Etudiant.objects.filter(
                niveau=Etudiant.Niveau.L3).order_by('nom', 'prenom')
        elif db_field.name == 'cible':
            kwargs['queryset'] = Etudiant.objects.filter(
                niveau=Etudiant.Niveau.L1).order_by('nom', 'prenom')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    @admin.display(description="Forcé", boolean=False)
    def est_affiche_comme_force(self, obj):
        if obj.statut == DemandeForcage.Statut.ACCEPTE:
            return format_html('<b style="color:#0a7f34;">Oui — 100/100</b>')
        if obj.statut == DemandeForcage.Statut.EN_ATTENTE:
            return format_html('<span style="color:#888;">en attente</span>')
        return "—"


# ============================================================
# Admin ParametreEvenement (singleton qui gère les phases)
# ============================================================

@admin.register(ParametreEvenement)
class ParametreEvenementAdmin(admin.ModelAdmin):
    list_display = ('phase_actuelle', 'date_fermeture_inscriptions',
                    'date_heure_teasing', 'date_heure_revelation',
                    'revelation_declenchee_manuellement')
    actions = [passer_en_verrouillage, passer_en_teasing, declencher_revelation]

    fieldsets = (
        ('Phase actuelle', {
            'fields': ('phase_actuelle', 'revelation_declenchee_manuellement'),
        }),
        ('Calendrier', {
            'fields': ('date_fermeture_inscriptions', 'date_heure_teasing',
                       'date_heure_revelation'),
        }),
    )
