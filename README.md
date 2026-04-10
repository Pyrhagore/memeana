# 🖼️ Meme Generator Pro

Meme Generator Pro est une plateforme web moderne permettant de créer, personnaliser, sauvegarder et partager des mèmes. Développée avec **Streamlit**, elle utilise **Cloudinary** pour le stockage d'images et **SQLAlchemy** (SQLite/PostgreSQL) pour la gestion des utilisateurs et la persistance des mèmes.

## 🚀 Fonctionnalités Clés

- **Authentification Persistante** : Créez un compte et restez connecté même après avoir actualisé la page.
- **Éditeur de Texte Avancé** : Positionnez manuellement vos textes (X/Y) via des curseurs intuitifs.
- **Bibliothèque de Modèles** : Choisissez parmi des modèles célèbres ou téléchargez votre propre image.
- **Filtres d'Images** : Appliquez des filtres Noir & Blanc, Sépia ou Inverser.
- **Réédition Intelligente** : Rechargez un mème depuis votre galerie pour le modifier à nouveau par la suite.
- **Partage Social** : Générez des liens proxy internes uniques pour partager vos créations sans exposer les URLs Cloudinary.

### 🛠️ Installation et Lancement

#### Sur Linux 🐧
```bash
# Accéder au dossier
cd "Projet Master"

# Créer un environnement virtuel
python3 -m venv venv

# Activer l'environnement
source venv/bin/activate

# Installer les dépendances
pip install -r requirements.txt

# Lancer
streamlit run app.py
```

#### Sur Windows 🪟
```powershell
# Accéder au dossier
cd "Projet Master"

# Créer un environnement virtuel
python -m venv venv

# Activer l'environnement
.\venv\Scripts\activate

# Installer les dépendances
pip install -r requirements.txt

# Lancer
streamlit run app.py
```

### 3. Variables d'environnement
Créez un fichier `.env` à la racine :
```env
CLOUDINARY_CLOUD_NAME=votre_nom
CLOUDINARY_API_KEY=votre_cle
CLOUDINARY_API_SECRET=votre_secret
DATABASE_URL=sqlite:///test.db
```

## ☁️ Déploiement (Render / Heroku / Streamlit Cloud)

Le projet est prêt à être déployé gratuitement sur **Render.com** :

1. **GitHub** : Poussez votre code sur un dépôt GitHub.
2. **New Web Service** sur Render :
   - Connectez votre dépôt.
   - **Environment** : `Python 3`.
   - **Build Command** : `pip install -r requirements.txt`.
   - **Start Command** : `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`.
3. **Variables d'environnement** : Dans l'onglet "Environment" sur Render, ajoutez vos clés Cloudinary (les mêmes que dans le `.env`).
4. **Base de données** : Pour une persistance réelle en ligne, créez une base **PostgreSQL** gratuite sur Render et copiez son `External Database URL` dans la variable `DATABASE_URL` de votre service web.

## 📁 Structure du Projet
- `app.py` : Logique principale de l'application (Backend & Frontend).
- `style.css` : Styles personnalisés (Teal Theme).
- `templates/` : Dossier contenant les modèles d'images de base.
- `test.db` : Base de données SQLite locale (générée automatiquement).

## 📄 Licence
Ce projet est réalisé dans le cadre du Master. 🎓
