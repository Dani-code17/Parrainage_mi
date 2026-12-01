# Commandes — Parrainage MIAGE

Toutes les commandes utiles, du démarrage local à la gestion en ligne.

> **Convention** : sur le serveur, se placer d'abord dans le projet et activer
> l'environnement. Toutes les commandes `manage.py` supposent cette étape faite.
>
> ```bash
> cd ~/parrainage && source venv/bin/activate
> ```

---

## 1. Démarrer le site

### En local (Windows)

```bat
run.bat
```

Ou manuellement :

```bash
venv\Scripts\python.exe manage.py runserver
```

> ⚠️ Toujours utiliser le Python du venv. `python manage.py` utilise le Python
> global, qui n'a pas les dépendances du projet.

### En ligne

Le site tourne en service permanent. Ces commandes servent à le piloter :

```bash
sudo systemctl status parrainage     # est-il en marche ?
sudo systemctl restart parrainage    # le redémarrer
sudo systemctl stop parrainage       # l'arrêter
sudo journalctl -u parrainage -f     # suivre les messages en direct
```

---

## 2. Mettre à jour le code en ligne

```bash
cd ~/parrainage && git pull && source venv/bin/activate \
  && pip install -r requirements.txt \
  && python manage.py migrate \
  && python manage.py collectstatic --noinput --clear \
  && sudo systemctl restart parrainage
```

Puis **Ctrl+Shift+R** dans le navigateur.

| Étape | Rôle |
|---|---|
| `git pull` | récupère le nouveau code |
| `pip install` | installe les dépendances ajoutées |
| `migrate` | met la base à jour |
| `collectstatic --clear` | reconstruit les fichiers statiques |
| `restart` | relance l'application |

---

## 3. ⭐ Remettre à zéro

### Entre deux simulations (le plus courant)

```bash
python manage.py remettre_a_zero
```

Efface les réponses et les associations, remet la phase à **inscription**.
**Conserve les 127 étudiants, leurs identifiants et leurs photos.**

La commande affiche ce qu'elle va supprimer et demande confirmation (`o`).

### Sans la confirmation

```bash
python manage.py remettre_a_zero --oui
```

### Tout effacer, y compris les étudiants

```bash
python manage.py remettre_a_zero --tout
```

Demande de taper `SUPPRIMER TOUT`. Ensuite, réimporter :

```bash
python manage.py importer_etudiants --mot-de-passe --export identifiants.csv
```

### Effacer aussi les photos

```bash
python manage.py shell -c "
from parrainage.models import Etudiant
print(Etudiant.objects.exclude(photo='').exclude(photo__isnull=True).update(photo=None), 'photo(s) effacée(s)')
"
rm -rf ~/parrainage/media/photos
```

---

## 4. Étudiants et identifiants

### Importer les listes

Les fichiers sont dans `donnees/` : `L1.csv`, `L3A.csv`, `L3B.csv`.

```bash
python manage.py importer_etudiants
```

### Tout réimporter depuis zéro

```bash
python manage.py importer_etudiants --reset
```

### Générer de nouveaux identifiants et exporter

```bash
python manage.py importer_etudiants --mot-de-passe --export identifiants.csv
```

C'est la **seule** façon d'obtenir un fichier avec tous les mots de passe :
Django n'enregistre qu'une empreinte, un mot de passe existant ne peut pas
être réaffiché.

### Importer sans créer de comptes

```bash
python manage.py importer_etudiants --sans-comptes
```

### Utiliser un autre dossier de listes

```bash
python manage.py importer_etudiants --dossier mon_dossier
```

### Récupérer le fichier et nettoyer

```bash
# Depuis ton PC, dans un NOUVEAU terminal (pas la session SSH)
scp ubuntu@51.222.205.47:/home/ubuntu/parrainage/identifiants.csv .
```

Puis **supprimer du serveur** :

```bash
rm ~/parrainage/identifiants.csv
```

> ⚠️ Ce fichier contient tous les mots de passe en clair. À distribuer
> individuellement, jamais collectivement.

---

## 5. Questionnaires de démonstration

Remplit les questionnaires avec des profils cohérents, pour tester le
matching et la révélation sans attendre les vrais étudiants.

```bash
python manage.py remplir_questionnaires --reset
```

| Option | Effet |
|---|---|
| `--reset` | réécrit aussi les questionnaires déjà remplis |
| `--niveau L1` ou `--niveau L3` | ne traite qu'un niveau |
| `--apercu` | montre le résultat sans rien enregistrer |
| `--exemple email@…` | affiche le détail d'un étudiant |

> ⚠️ Ce sont des **données de démonstration**. Avant le vrai événement :
> `python manage.py remettre_a_zero`

---

## 6. Phases de l'événement

### Depuis l'admin (recommandé)

**https://parrainage-mi.abrdns.com/admin/** → *Paramètre de l'événement* :

1. Cocher la ligne
2. Action → *Passer en phase Verrouillage* / *Teasing* / **FORCER LA RÉVÉLATION**
3. Envoyer

### En ligne de commande

```bash
python manage.py shell -c "
from parrainage.models import ParametreEvenement
p = ParametreEvenement.obtenir()
p.phase_actuelle = 'teasing'          # inscription | verrouille | teasing | revelation
p.save()
print('Phase :', p.phase_actuelle)
"
```

### Déclencher la révélation

```bash
python manage.py shell -c "
from parrainage.models import ParametreEvenement
p = ParametreEvenement.obtenir()
p.phase_actuelle = 'revelation'
p.revelation_declenchee_manuellement = True
p.save()
print('Révélation déclenchée')
"
```

---

## 7. Comptes d'administration

### Créer un superutilisateur

```bash
python manage.py createsuperuser
```

### Créer un compte précis

```bash
python manage.py shell -c "
from django.contrib.auth.models import User
u, cree = User.objects.get_or_create(username='PCO', defaults={'email': 'pco@miage.ci'})
u.set_password('PCOHAKEEM2026'); u.is_staff = True; u.is_superuser = True; u.is_active = True; u.save()
print('créé' if cree else 'mis à jour')
"
```

### Changer un mot de passe

```bash
python manage.py shell -c "
from django.contrib.auth.models import User
u = User.objects.get(username='PCO'); u.set_password('NouveauMotDePasse'); u.save()
print('mot de passe changé')
"
```

### Lister les superutilisateurs

```bash
python manage.py shell -c "
from django.contrib.auth.models import User
print(list(User.objects.filter(is_superuser=True).values_list('username', flat=True)))
"
```

### Supprimer un compte

```bash
python manage.py shell -c "
from django.contrib.auth.models import User
User.objects.filter(username='admin').delete(); print('supprimé')
"
```

---

## 8. Vérifier l'état

### État complet de l'événement

```bash
python manage.py shell -c "
from parrainage.models import Etudiant, ReponseQuestionnaire, DemandeForcage, ParametreEvenement
p = ParametreEvenement.obtenir()
print('Étudiants      :', Etudiant.objects.count(),
      '(L1:', Etudiant.objects.filter(niveau='L1').count(),
      '| L3:', Etudiant.objects.filter(niveau='L3').count(), ')')
print('Ont répondu    :', Etudiant.objects.filter(a_valide_questionnaire=True).count())
print('Avec photo     :', Etudiant.objects.exclude(photo='').exclude(photo__isnull=True).count())
print('Questionnaires :', ReponseQuestionnaire.objects.count())
print('Associations   :', DemandeForcage.objects.count())
print('Phase          :', p.phase_actuelle, '| révélation :', p.revelation_declenchee_manuellement)
"
```

### Résultat du matching, sans rien changer

```bash
python manage.py shell -c "
from parrainage.matching import calculer_matchs, statistiques
s = statistiques(); m = calculer_matchs()
print('Binômes formés :', len(m), '| capacité par L3 :', s['capacite'])
for x in m[:5]:
    print(' ', x['l1'].nom_complet, '×', x['l3'].nom_complet, '->', x['score_affichage'])
"
```

### Simplement vérifier que le projet est sain

```bash
python manage.py check
```

---

## 9. Sauvegardes

### Sauvegarder la base

```bash
pg_dump parrainage > ~/sauvegarde_$(date +%F_%H%M).sql
```

### Lister les sauvegardes

```bash
ls -lh ~/sauvegarde_*.sql
```

### Restaurer

```bash
psql parrainage < ~/sauvegarde_2026-12-01_1830.sql
```

> 💡 **Réflexe** : sauvegarder **avant** chaque `remettre_a_zero`. Aucune
> remise à zéro n'est annulable.

---

## 10. Dépannage

| Symptôme | Commande |
|---|---|
| Le site ne répond pas | `sudo systemctl status parrainage` |
| Erreur au démarrage | `sudo journalctl -u parrainage -n 50` |
| Erreurs Nginx | `sudo tail -f /var/log/nginx/error.log` |
| Page sans style | `python manage.py collectstatic --noinput --clear` |
| Modèles changés | `python manage.py migrate` |
| Syntaxe Nginx | `sudo nginx -t` |
| Recharger Nginx | `sudo systemctl reload nginx` |

### Vérifier les fichiers statiques servis

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://parrainage-mi.abrdns.com/static/parrainage/css/style.css
```

Doit répondre **200**.

### Vérifier le certificat HTTPS

```bash
sudo certbot certificates
```

---

## 11. Aide-mémoire

```bash
# --- Local ---
run.bat                                        # démarrer

# --- En ligne : préparation ---
cd ~/parrainage && source venv/bin/activate    # à faire à chaque session SSH

# --- Mise à jour ---
git pull && pip install -r requirements.txt && python manage.py migrate \
  && python manage.py collectstatic --noinput --clear && sudo systemctl restart parrainage

# --- Cycle d'un test ---
python manage.py remettre_a_zero               # base propre
python manage.py remplir_questionnaires --reset  # (optionnel) faux questionnaires

# --- Production ---
python manage.py importer_etudiants --mot-de-passe --export identifiants.csv
rm identifiants.csv                            # après distribution

# --- Jour J ---
python manage.py shell -c "from parrainage.models import ParametreEvenement; p=ParametreEvenement.obtenir(); p.phase_actuelle='teasing'; p.save()"

# --- Sauvegarde ---
pg_dump parrainage > ~/sauvegarde_$(date +%F_%H%M).sql
```
