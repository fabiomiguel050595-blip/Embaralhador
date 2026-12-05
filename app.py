import streamlit as st
import easyocr
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import random
import re
import io
import os

st.set_page_config(page_title="Gerador de Artes Combo", layout="centered")

st.title("🎨 Gerador de Combo Automático")
st.write("Envie a foto original com os dados e a sua base modelo para preencher e embaralhar os códigos.")

@st.cache_resource
def carregar_ocr():
    return easyocr.Reader(['pt'], gpu=False)

reader = carregar_ocr()

def pegar_fonte(tamanho):
    caminhos_possiveis = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    ]
    for caminho in caminhos_possiveis:
        if os.path.exists(caminho):
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default(size=tamanho)

col1, col2 = st.columns(2)
with col1:
    foto1_file = st.file_uploader("1️⃣ Foto Original (Dados)", type=["jpg", "jpeg", "png"])
with col2:
    foto2_file = st.file_uploader("2️⃣ Foto Base (Modelo)", type=["jpg", "jpeg", "png"])

def extrair_dados(img_pil):
    W1, H1 = img_pil.size
    imagem_np = np.array(img_pil)
    resultados = reader.readtext(imagem_np)
    textos = [res[1] for res in resultados]
    texto_completo = " | ".join(textos)
    
    # 1. Ciclo
    ciclo_match = re.search(r'CICLO\s*(\d+)', texto_completo, re.IGNORECASE)
    ciclo = ciclo_match.group(1) if ciclo_match else "19"
    
    # 2. Pontos
    pts_match = re.search(r'(\d+)\s*pts', texto_completo, re.IGNORECASE)
    pts = pts_match.group(1) if pts_match else "50"
    
    # 3. Complemento do nome do combo (padrão ATIVAÇÃO)
    complemento_combo = "ATIVAÇÃO"
    for nivel in ["BRONZE", "PRATA", "OURO", "DIAMANTE", "EXCLUSIVO"]:
        if nivel in texto_completo.upper():
            complemento_combo = nivel
            break
                
    # 4. Preços (2x e Valor Total)
    parcela_match = re.search(r'2\s*[xX]\s*R\$\s*([\d.,]+)', texto_completo)
    valor_parcela = parcela_match.group(1) if parcela_match else ""
    
    todos_valores = re.findall(r'R\$\s*([\d.,]+)', texto_completo)
    valor_total = ""
    if len(todos_valores) >= 2:
        for v in reversed(todos_valores):
            if v != valor_parcela and "93,24" not in v and "92,96" not in v:
                valor_total = v
                break
    if not valor_total and todos_valores:
        valor_total = todos_valores[-1]

    # 5. Leitura focada apenas na coluna exata dos códigos para pegar a quantidade certa
    box_ancora = None
    for (bbox, texto, prob) in resultados:
        if "DIGO" in texto.upper() or "COD" in texto.upper():
            box_ancora = bbox
            break

    if box_ancora is not None:
        x_anc = min(p[0] for p in box_ancora)
        y_anc = min(p[1] for p in box_ancora)
        recorte = img_pil.crop((
            max(0, int(x_anc - W1 * 0.05)),
            max(0, int(y_anc)),
            min(W1, int(x_anc + W1 * 0.32)),
            min(H1, int(y_anc + H1 * 0.35))
        ))
    else:
        recorte = img_pil.crop((int(W1 * 0.55), int(H1 * 0.05), W1, int(H1 * 0.50)))

    recorte_contraste = ImageEnhance.Contrast(recorte).enhance(1.4)
    res_cods = reader.readtext(np.array(recorte_contraste), text_threshold=0.4, low_text=0.3)
    res_cods.sort(key=lambda item: item[0][0][1])

    codigos = []
    padrao = re.compile(r'(\d{5,7})(?:\s*[xX*×]?\s*(\d+))?')
    for (bbox, texto, prob) in res_cods:
        if "R$" in texto or "," in texto or "/" in texto or "%" in texto:
            continue
        for numero, qtd in padrao.findall(texto):
            cod = f"{numero} {qtd}" if (qtd and qtd != "1") else numero
            if cod not in codigos:
                codigos.append(cod)
    
    return {
        "ciclo": ciclo,
        "pts": pts,
        "complemento_combo": complemento_combo,
        "parcela": valor_parcela,
        "total": valor_total,
        "codigos": codigos
    }

if foto1_file and foto2_file:
    img1 = Image.open(foto1_file).convert("RGB")
    img2 = Image.open(foto2_file).convert("RGB")
    
    st.image([img1, img2], caption=["Foto 1 (Dados)", "Foto 2 (Base)"], width=250)
    
    if st.button("🚀 Gerar Arte e Embaralhar Códigos", type="primary", use_container_width=True):
        with st.spinner("Lendo dados e montando a arte..."):
            dados = extrair_dados(img1)
            
            codigos_embaralhados = dados["codigos"].copy()
            if len(codigos_embaralhados) > 1:
                while codigos_embaralhados == dados["codigos"]:
                    random.shuffle(codigos_embaralhados)
            
            arte_final = img2.copy()
            W, H = arte_final.size
            draw = ImageDraw.Draw(arte_final)
            
            # Fontes calibradas
            f_ciclo = pegar_fonte(int(W * 0.043))
            f_pts = pegar_fonte(int(W * 0.055))
            f_combo = pegar_fonte(int(W * 0.056))
            f_preco = pegar_fonte(int(W * 0.058))
            f_cod = pegar_fonte(int(W * 0.032))
            
            # 1. CICLO 19
            draw.text((int(W * 0.178), int(H * 0.002)), dados["ciclo"], fill=(255, 255, 255), font=f_ciclo, stroke_width=1)
            
            # 2. 50 PTS
            bbox_pts = draw.textbbox((0, 0), dados["pts"], font=f_pts)
            larg_pts = bbox_pts[2] - bbox_pts[0]
            draw.text((int(W * 0.822) - larg_pts, int(H * 0.034)), dados["pts"], fill=(255, 255, 255), font=f_pts, stroke_width=1)
            
            # 3. Limpa a área do título e escreve "COMBO ATIVAÇÃO" limpo e centralizado
            draw.rectangle([int(W * 0.10), int(H * 0.115), int(W * 0.90), int(H * 0.190)], fill=(255, 255, 255))
            titulo_completo = f"COMBO {dados['complemento_combo']}"
            bbox_t = draw.textbbox((0, 0), titulo_completo, font=f_combo)
            x_titulo = (W - (bbox_t[2] - bbox_t[0])) // 2
            draw.text((x_titulo, int(H * 0.130)), titulo_completo, fill=(24, 34, 86), font=f_combo, stroke_width=1)
            
            # 4. Preço 2xR$
            draw.text((int(W * 0.530), int(H * 0.213)), dados["parcela"], fill=(0, 0, 0), font=f_preco, stroke_width=1)
            
            # 5. Preço R$ Total
            draw.text((int(W * 0.505), int(H * 0.275)), dados["total"], fill=(0, 0, 0), font=f_preco, stroke_width=1)
            
            # 6. Códigos embaralhados CENTRALIZADOS abaixo de "CÓD"
            centro_cod_x = int(W * 0.080)
            y_cod = int(H * 0.252)
            espacamento = int(H * 0.034)
            
            for cod in codigos_embaralhados:
                bbox_cod = draw.textbbox((0, 0), cod, font=f_cod)
                larg_cod = bbox_cod[2] - bbox_cod[0]
                x_cod = centro_cod_x - (larg_cod // 2)
                draw.text((x_cod, y_cod), cod, fill=(0, 0, 0), font=f_cod)
                y_cod += espacamento
                
            st.success(f"Arte gerada com sucesso! ({len(codigos_embaralhados)} códigos)")
            st.image(arte_final, caption="Resultado Final", use_container_width=True)
            
            buf = io.BytesIO()
            arte_final.save(buf, format="JPEG", quality=95)
            st.download_button(
                label="⬇️ Baixar Arte Pronta",
                data=buf.getvalue(),
                file_name=f"combo_ciclo_{dados['ciclo']}.jpg",
                mime="image/jpeg",
                use_container_width=True
            )
