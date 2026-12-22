import base64
import os

import requests
import streamlit as st

API_URL = os.environ.get("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Assistant radiographies", page_icon="🩻")
st.title("Assistant IA multi-radiographies")
st.caption("Démonstration technique, non clinique. Le médecin garde la décision.")

# L'API demande une connexion (voir app/auth.py) : la session garde le cookie entre deux clics.
if "api" not in st.session_state:
    st.session_state.api = requests.Session()
with st.sidebar:
    st.subheader("Connexion")
    identifiant = st.text_input("Matricule (RAD-… ou ADM-…)")
    mot_de_passe = st.text_input("Mot de passe", type="password")
    if st.button("Se connecter"):
        try:
            rep = st.session_state.api.post(f"{API_URL}/auth/connexion", timeout=30,
                                            json={"identifiant": identifiant, "mot_de_passe": mot_de_passe})
            if rep.ok:
                st.success(f"Connecté : {rep.json()['nom']}")
            else:
                st.error(rep.json().get("detail", rep.text))
        except requests.RequestException as e:
            st.error(f"API injoignable : {e}")

file = st.file_uploader("Charger une radiographie", type=["png", "jpg", "jpeg"])

if file is not None:
    st.image(file, caption="Radio chargée", width=320)
    if st.button("Analyser"):
        try:
            r = st.session_state.api.post(f"{API_URL}/predict", files={"file": (file.name, file.getvalue())}, timeout=60)
        except requests.RequestException as e:
            st.error(f"API injoignable : {e}")
            st.stop()
        if r.status_code != 200:
            st.error(r.json().get("detail", r.text))
            st.stop()
        res = r.json()
        if res["status"] == "unknown_type":
            st.warning(res["message"])
            st.caption(f"Confiance du routeur : {res['router_confidence']:.0%}")
        else:
            st.subheader(f"Type de radio : {res['radio_type']}")
            st.metric("Résultat", res["label"], f"confiance {res['confidence']:.0%}")
            if res["uncertain"]:
                st.warning("Résultat incertain, à vérifier par le médecin.")
            legende = "Zone regardée (Grad-CAM)"
            if res.get("heatmap_label"):
                legende += f" pour : {res['heatmap_label']}"
                if res["label"] == "saine":
                    legende += " (non détecté, le plus probable)"
            st.image(base64.b64decode(res["heatmap_png_base64"]), caption=legende, width=384)
            st.caption("La carte montre où le modèle a regardé. Elle ne prouve pas la cause du diagnostic.")
            st.caption(f"Modèle {res['model_version']} · {res['latency_ms']} ms")
            st.info(res["disclaimer"])
