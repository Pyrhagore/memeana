# --- IMPORTATIONS ---
import streamlit as st              # Importe le framework Streamlit pour créer l'interface web
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter # Importe les outils de traitement d'images de Pillow
import io                           # Pour gérer les flux de données binaires en mémoire (éviter d'écrire sur le disque)
import os                           # Pour interagir avec le système d'exploitation (chemins de fichiers, variables d'env)
import urllib.parse                 # Pour encoder proprement les textes dans les URLs (liens de partage)
import requests                    # Pour effectuer des requêtes réseau (télécharger les images depuis le cloud)
from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey, Text # Composants ORM pour la base de données
from sqlalchemy.orm import declarative_base, sessionmaker # Pour définir les modèles et gérer les sessions de base de données
import cloudinary                   # Bibliothèque pour interagir avec le service Cloudinary
import cloudinary.uploader          # Outil spécifique pour envoyer des fichiers sur le cloud
from dotenv import load_dotenv      # Pour charger automatiquement les secrets depuis le fichier .env
import hashlib                      # Pour transformer les mots de passe en empreintes numériques (sécurité)
import secrets                      # Pour générer des jetons (tokens) aléatoires et sécurisés
import datetime                     # Pour manipuler les dates (ex: date de création d'un mème)
import glob                         # Pour l'exploration de dossiers (chercher les fichiers .png)

# --- INITIALISATION ---
load_dotenv()                       # Charge les variables CLOUDINARY_API_KEY, etc., du fichier .env vers le code

# Configuration de l'apparence Streamlit
st.set_page_config(
    page_title="Meme Generator Pro", # Titre affiché sur l'onglet du navigateur
    page_icon="🎨",                   # Icône de l'onglet
    layout="wide"                    # Utilise toute la largeur de l'écran pour l'interface
)

# Fonction utilitaire pour charger du CSS
def load_css(file_path):
    if os.path.exists(file_path):    # Vérifie si le fichier style.css existe sur le disque
        with open(file_path) as f:   # Ouvre le fichier en mode lecture
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True) # Injecte le code CSS dans le HTML de la page

load_css("style.css")                # Applique nos styles personnalisés (couleurs teal, boutons arrondis)

# Gestion de la session utilisateur
if 'user' not in st.session_state:   # Si la variable 'user' n'existe pas encore dans la mémoire de streamlit
    st.session_state.user = None     # On l'initialise à Vide (personne n'est connecté)
if 'last_meme_url' not in st.session_state: # Pour garder en mémoire le dernier mème créé (pour le partage)
    st.session_state.last_meme_url = None

# --- DATABASE SETUP ---
DB_URL = os.getenv("DATABASE_URL", "sqlite:///test.db") # Récupère l'URL de la base (Postgres) ou utilise SQLite par défaut

def get_engine(url):
    try:
        tmp_engine = create_engine(url)          # Tente de créer le moteur de connexion
        with tmp_engine.connect() as conn:       # Teste si la connexion est réellement possible
            return tmp_engine                    # Succès : on renvoie le moteur
    except Exception:
        return create_engine("sqlite:///test.db") # Échec : on bascule sur une base de secours locale (SQLite)

engine = get_engine(DB_URL)                      # Initialisation du moteur de base de données
SessionLocal = sessionmaker(bind=engine)         # Prépare l'usine à sessions pour les requêtes SQL
Base = declarative_base()                        # Classe de base pour définir nos modèles (tables)

# Modèle de la table 'users'
class User(Base):
    __tablename__ = "users"                      # Nom réel de la table en SQL
    id = Column(Integer, primary_key=True)       # Identifiant unique numérique
    username = Column(String(50), unique=True)   # Nom d'utilisateur unique
    password = Column(String(255))               # Mot de passe hashé
    session_key = Column(String(100), unique=True) # Jeton pour rester connecté après F5

    def __init__(self, username, password):      # Constructeur appelé à la création d'un utilisateur
        self.username = username
        self.password = password
        self.session_key = secrets.token_hex(16) # Génère un jeton de session unique

# Modèle de la table 'memes'
class Meme(Base):
    __tablename__ = "memes"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id")) # Lien vers l'utilisateur propriétaire
    url = Column(Text)                           # URL finale de l'image (mème fini) sur le cloud
    short_id = Column(String(20), unique=True)   # ID court pour le lien de partage (ex: /?m=ABC)
    base_url = Column(Text)                      # URL de l'image d'origine (sans texte) pour la réédition
    top_text = Column(Text)                      # Paramètre texte haut
    bottom_text = Column(Text)                   # Paramètre texte bas
    text_size = Column(Integer)                  # Taille de police
    text_color = Column(String(20))              # Couleur choisie
    x_haut = Column(Integer)                     # Position horizontale texte haut
    y_haut = Column(Integer)                     # Position verticale texte haut
    x_bas = Column(Integer)                      # Position horizontale texte bas
    y_bas = Column(Integer)                      # Position verticale texte bas
    filter_name = Column(String(50))             # Filtre appliqué (N&B, Sépia...)
    created_at = Column(DateTime, default=datetime.datetime.utcnow) # Date d'enregistrement

    def __init__(self, user_id, url, **kwargs):  # Constructeur avec arguments nommés variables (**kwargs)
        self.user_id = user_id
        self.url = url
        self.short_id = secrets.token_urlsafe(8) # Génère un identifiant court et élégant
        for key, value in kwargs.items():        # Boucle sur toutes les métadonnées passées en argument
            setattr(self, key, value)           # Enregistre dynamiquement les paramètres (xh, yh, etc.)

Base.metadata.create_all(bind=engine)           # Scénarise et crée les tables SQL réelles si elles n'existent pas

# --- CLOUDINARY CONFIG ---
cloudinary.config(                              # Transmet nos identifiants secrets à Cloudinary
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key = os.getenv("CLOUDINARY_API_KEY"),
    api_secret = os.getenv("CLOUDINARY_API_SECRET"),
    secure = True                               # Force l'utilisation du HTTPS pour la sécurité
)

# --- IMAGE TOOLS ---
def get_system_font(taille):
    # Liste de polices courantes sur Linux (Server) et Windows (Local)
    fonts = ["/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf", "Arial.ttf"]
    for path in fonts:                          # Pour chaque chemin de police testé
        try: return ImageFont.truetype(path, taille) # Tente de charger la police
        except: continue                        # Sinon passe à la suivante
    return ImageFont.load_default()             # Fallback sur la police moche par défaut si rien n'est trouvé

def apply_filters(image, filter_name):
    if filter_name == "Noir & Blanc":           # Si l'utilisateur a choisi Noir & Blanc
        return ImageOps.grayscale(image).convert("RGB") # Transforme en niveau de gris puis repasse en RGB
    elif filter_name == "Sépia":                # Si Sépia
        sepia = ImageOps.grayscale(image).convert("RGB") # Base grise
        data = [(int(r*0.393 + g*0.769 + b*0.189), int(r*0.349 + g*0.686 + b*0.168), int(r*0.272 + g*0.534 + b*0.131)) for r,g,b in sepia.getdata()] # Matrice sépia
        sepia.putdata([tuple(min(v,255) for v in p) for p in data]) # Applique la couleur chaude
        return sepia
    elif filter_name == "Inverser":             # Si Inversion
        return ImageOps.invert(image)           # Inverse les couleurs (négatif)
    return image                                # Filtre "Aucun" : on renvoie l'image intacte

def creer_meme(image, th, tb, size, color, ph, pb):
    img = image.copy()                          # On travaille sur une copie pour ne pas abîmer l'originale
    draw = ImageDraw.Draw(img)                  # Ouvre un "calque de dessin" sur l'image
    w, h = img.size                             # Récupère largeur et hauteur réelles de l'image
    font = get_system_font(size)                # Charge la police à la bonne taille
    
    def render(text, rx, ry):                   # Sous-fonction pour dessiner UN texte centré
        if not text: return                     # Si pas de texte, on ne fait rien
        tx, ty = (rx/100)*w, (ry/100)*h         # Calcul des pixels réels selon les pourcentages des sliders
        bbox = draw.textbbox((0,0), text, font=font) # Mesure la taille du texte (boîte englobante)
        x = tx - (bbox[2]-bbox[0])/2            # Centre horizontalement
        y = ty - (bbox[3]-bbox[1])/2            # Centre verticalement
        draw.text((x, y), text, font=font, fill=color, stroke_width=3, stroke_fill="black") # Dessine (Text + Contour)

    render(th, ph[0], ph[1])                    # Dessine le texte du haut
    render(tb, pb[0], pb[1])                    # Dessine le texte du bas
    return img                                  # Renvoie l'image finalisée

# --- SHARE TOOLS ---
def display_share(url):
    enc = urllib.parse.quote(url)               # Encode l'URL (remplace les espaces/caractères spéciaux)
    st.write("📢 **Partagez ce mème :**")
    c1, c2, c3 = st.columns(3)                   # Crée 3 colonnes pour les réseaux sociaux
    c1.markdown(f'<a href="https://twitter.com/intent/tweet?url={enc}" target="_blank" class="share-btn">Twitter</a>', unsafe_allow_html=True)
    c2.markdown(f'<a href="https://api.whatsapp.com/send?text={enc}" target="_blank" class="share-btn">WhatsApp</a>', unsafe_allow_html=True)
    c3.markdown(f'<a href="https://www.facebook.com/sharer/sharer.php?u={enc}" target="_blank" class="share-btn">Facebook</a>', unsafe_allow_html=True)
    st.code(url, language=None)                 # Affiche l'URL dans un bloc copiable

# URL de base de l'app (à changer lors du déploiement réel)
BASE_URL = "http://localhost:8501"

# --- RE-EDIT LOGIC ---
if 'edit_load' in st.session_state:             # Si quelqu'un vient de cliquer sur "Éditer" dans la galerie
    db = SessionLocal()                         # Ouvre une connexion à la DB
    m = db.query(Meme).get(st.session_state.edit_load) # Récupère le mème par son ID
    db.close()                                  # Referme la connexion
    if m:                                       # Si mème trouvé
        st.session_state.update({               # On injecte tous les paramètres SQL dans la mémoire de Streamlit
            "t_haut": m.top_text, "t_bas": m.bottom_text, 
            "size": m.text_size, "color": m.text_color,
            "xh": m.x_haut, "yh": m.y_haut, "xb": m.x_bas, "yb": m.y_bas,
            "filtre": m.filter_name, "loaded_base_url": m.base_url
        })
    del st.session_state.edit_load              # Nettoie le signal de déclenchement

# --- VIEWER LOGIC ---
if "m" in st.query_params:                      # Si l'URL contient ?m=... (lien partagé)
    db = SessionLocal()                         # Ouvre DB
    meme = db.query(Meme).filter_by(short_id=st.query_params["m"]).first() # Cherche le short_id
    db.close()                                  # Ferme DB
    if meme:                                    # Si trouvé
        st.markdown("<h1>🖼️ Meme Viewer</h1>", unsafe_allow_html=True)
        st.image(meme.url, use_container_width=True) # Affiche l'image partagée
        st.divider()
        display_share(f"{BASE_URL}/?m={meme.short_id}") # Propose de repartager
        if st.button("✨ Créer le mien"):        # Bouton pour aller à l'éditeur
            st.query_params.clear()             # Enlever le ?m=...
            st.rerun()                          # Redémarrer l'app
        st.stop()                               # Stop l'exécution ici (n'affiche pas l'éditeur)

# --- UI HEADER ---
st.markdown("<h1>🖼️🖼️🖼️ MEME GENERATOR Pro 🖼️</h1>", unsafe_allow_html=True)

# --- AUTHENTICATION (Sidebar) ---
st.sidebar.title("🔐 Connexion")
if st.session_state.user is None:               # Si personne n'est connecté
    if "sid" in st.query_params:                # Tente de se reconnecter via le jeton dans l'URL (sid)
        db = SessionLocal()
        u = db.query(User).filter_by(session_key=st.query_params["sid"]).first()
        db.close()
        if u: st.session_state.user = u; st.rerun() # Si jeton valide, connecte l'utilisateur

    choice = st.sidebar.radio("Menu", ["Connexion", "Inscription"]) # Menu radio dans la barre latérale
    if choice == "Connexion":
        u = st.sidebar.text_input("Username")   # Champ nom
        p = st.sidebar.text_input("Password", type="password") # Champ password masqué
        if st.sidebar.button("Se connecter"):   # Clic bouton connexion
            db = SessionLocal()
            user = db.query(User).filter_by(username=u, password=hashlib.sha256(p.encode()).hexdigest()).first() # Cherche et vérifie password
            if user:
                user.session_key = secrets.token_hex(16) # Régénère un nouveau jeton
                db.commit()                     # Sauvegarde en DB
                st.session_state.user = user     # Met en session Streamlit
                st.query_params["sid"] = user.session_key # Ajoute le jeton à l'URL
                db.close()
                st.rerun()                      # Rafraîchit tout
            else: st.sidebar.error("Erreur")    # Alerte erreur
    else:                                       # Sinon si Inscription
        nu = st.sidebar.text_input("Choisis un nom")
        np = st.sidebar.text_input("Mot de passe", type="password")
        if st.sidebar.button("S'inscrire"):
            db = SessionLocal()
            db.add(User(nu, hashlib.sha256(np.encode()).hexdigest())) # Ajoute nouvel utilisateur
            db.commit()
            st.sidebar.success("Inscrit !")     # Confirmation
            db.close()
else:                                           # Si déjà connecté
    st.sidebar.write(f"Salut, **{st.session_state.user.username}** !")
    if st.sidebar.button("🚪 Déconnexion"):      # Bouton pour sortir
        st.query_params.clear(); st.session_state.user = None; st.rerun()

# --- EDITOR STEP 1 (Base selection) ---
if st.session_state.get('loaded_base_url'):      # Si on est en train de recharger un mème (Réédition)
    with st.spinner("Chargement de l'image..."): # Petite roue de chargement
        url = st.session_state.loaded_base_url
        if "templates/" in url: st.session_state.img_pil_base = Image.open(url).convert("RGB") # Charge localement si template
        else: st.session_state.img_pil_base = Image.open(io.BytesIO(requests.get(url).content)).convert("RGB") # Sinon télécharge
        st.session_state.base_image_url = url   # Garde l'URL source
    del st.session_state.loaded_base_url         # Nettoyage

st.write("### 🚀 Étape 1 : Choisir votre base")
src = st.radio("Source :", ["Téléchargement", "Modèles"], horizontal=True) # Choisir entre fichier local ou galerie interne

if src == "Téléchargement":
    f = st.file_uploader("Image (PNG, JPG)", type=['png', 'jpg', 'jpeg']) # Champ de dépôt de fichier
    if f:                                       # Dès qu'un fichier est déposé
        st.session_state.img_pil_base = Image.open(f).convert("RGB") # On le charge en mémoire
        st.session_state.base_image_url = None   # Pas d'URL source cloud pour l'instant
        if 'selected_template' in st.session_state: del st.session_state.selected_template
else:                                           # Sinon si Modèles
    tmpls = glob.glob("templates/*.png")        # Liste tous les fichiers .png du dossier templates
    if tmpls:
        cols = st.columns(min(len(tmpls), 4))    # Affiche les images dans une grille de colonnes
        for i, t in enumerate(tmpls):
            with cols[i % 4]:
                st.image(t, use_container_width=True) # Affiche la miniature du modèle
                if st.button(f"Choisir", key=f"t_{i}"): # Clic pour sélectionner ce modèle
                    st.session_state.update({"img_pil_base": Image.open(t).convert("RGB"), "base_image_url": t, "selected_template": t})
                    st.rerun()                  # Recharge l'app pour voir l'éditeur immédiatement

img_pil = st.session_state.get('img_pil_base')  # On récupère l'image active depuis la mémoire

# --- EDITOR STEP 2 (Customization) ---
if img_pil:                                     # N'affiche l'éditeur QUE si une image est sélectionnée
    st.divider()
    c_img, c_opt = st.columns([1.5, 1], gap="large") # Mise en page 2 colonnes (Aperçu à gauche, Réglages à droite)
    
    with c_opt:                                 # Partie Réglages
        st.write("### ✍️ Personnalisation")
        th = st.text_input("Texte Haut", value=st.session_state.get('t_haut', "")) # Champ texte haut (pré-rempli si réédition)
        tb = st.text_input("Texte Bas", value=st.session_state.get('t_bas', ""))   # Champ texte bas
        with st.expander("🎨 Style & Filtres"): # Section repliable pour les détails esthétiques
            sz = st.slider("Taille", 20, 200, st.session_state.get('size', 80))    # Curseur taille
            cl = st.color_picker("Couleur", st.session_state.get('color', "#FFFFFF")) # Sélecteur couleur pipettable
            flts = ["Aucun", "Noir & Blanc", "Sépia", "Inverser"]                 # Liste filtres
            idx = flts.index(st.session_state.get('filtre', 'Aucun'))            # Récupération de l'index sauvegardé
            fn = st.selectbox("Effet", flts, index=idx)                          # Menu déroulant filtres
        
        st.write("📍 **Positionnement**")
        cx1, cx2 = st.columns(2)                # 2 petites colonnes pour les sliders X/Y
        xh = cx1.slider("Haut X", 0, 100, st.session_state.get('xh', 50))
        yh = cx1.slider("Haut Y", 0, 100, st.session_state.get('yh', 10))
        xb = cx2.slider("Bas X", 0, 100, st.session_state.get('xb', 50))
        yb = cx2.slider("Bas Y", 0, 100, st.session_state.get('yb', 90))

    final = apply_filters(img_pil, fn)          # On applique d'abord le filtre visuel sur l'image source
    meme = creer_meme(final, th, tb, sz, cl, (xh, yh), (xb, yb)) # On dessine ensuite les textes par dessus
    
    with c_img:                                 # Partie Aperçu
        st.image(meme, use_container_width=True) # Affiche le mème final en temps réel
        buf = io.BytesIO()                      # Crée un espace vide en mémoire vive
        meme.save(buf, format="PNG")            # Sauvegarde le mème fini dans cet espace au format PNG
        
        b1, b2, b3 = st.columns(3)               # 3 boutons d'actions finales
        if b1.button("👌 Sauvegarder"):            # Action : Enregistrer sur le compte
            if st.session_state.user:           # Vérifie si l'utilisateur est bien connecté
                with st.spinner("Enregistrement..."):
                    res_m = cloudinary.uploader.upload(buf.getvalue(), folder="memes") # Envoie le mème fini sur Cloudinary
                    b_url = st.session_state.get('base_image_url') # Cherche si on a déjà une URL d'image source
                    if not b_url or "templates/" not in b_url: # Si image locale (téléversée), on doit l'envoyer aussi
                        tmp = io.BytesIO(); img_pil.save(tmp, format="PNG"); res_b = cloudinary.uploader.upload(tmp.getvalue(), folder="bases")
                        b_url = res_b.get("secure_url") # On récupère son URL pour pouvoir rééditer plus tard
                    
                    db = SessionLocal(); db.add(Meme(st.session_state.user.id, res_m.get("secure_url"), top_text=th, bottom_text=tb, text_size=sz, text_color=cl, x_haut=xh, y_haut=yh, x_bas=xb, y_bas=yb, filter_name=fn, base_url=b_url)); db.commit(); db.close() # Tout sauvegarder dans le SQL
                    st.success("Enregistré !")
            else: st.warning("Connecte-toi !")   # Rappel si déconnecté
            
        if b2.button("🔗 Lien Public"):           # Action : Créer un lien jetable sans compte
            res = cloudinary.uploader.upload(buf.getvalue(), folder="tmp") # Upload cloud immédiat
            db = SessionLocal(); m = Meme(None, res.get("secure_url")); db.add(m); db.commit(); lid = m.short_id; db.close() # SQL rapide
            st.session_state.last_meme_url = f"{BASE_URL}/?m={lid}" # Garde le lien dans l'URL de l'app
            st.rerun()

        b3.download_button("📥 Télécharger", data=buf.getvalue(), file_name="meme.png") # Action : Exportation PC directe

    if st.session_state.last_meme_url:           # Si un lien de partage a été généré
        st.divider(); display_share(st.session_state.last_meme_url) # Affiche les gros boutons Twitter/WhatsApp

# --- GALERIE PERSONNELLE ---
if st.session_state.user:                       # Si connecté
    st.divider(); st.header(f"🖼️ Ta Bibliothèque")
    db = SessionLocal()
    m_list = db.query(Meme).filter_by(user_id=st.session_state.user.id).order_by(Meme.created_at.desc()).all() # Liste mèmes du plus récent au plus vieux
    db.close()
    if m_list:                                  # S'il y a des mèmes
        cols = st.columns(4)                    # Grille de 4 colonnes
        for i, m in enumerate(m_list):          # Pour chaque mème trouvé en base
            with cols[i % 4]:
                st.image(m.url, use_container_width=True) # Affiche la miniature du mème fini
                if st.button("✏️ Éditer", key=f"e_{m.id}"): # Bouton pour re-charger ce mème précis
                    st.session_state.edit_load = m.id; st.rerun() # Donne l'ID signal à Streamlit et rafraîchit
    else: st.info("Ta galerie est vide.")       # Si aucun mème sauvegardé