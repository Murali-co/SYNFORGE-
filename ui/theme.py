"""SynForge minimal surreal collage presentation layer.

Drop-in replacement for ui/theme.py. No generation, file export or backend logic
is modified. Hero artwork is stored in ui/assets/surreal_collage.webp.
"""
from __future__ import annotations

import base64
import html
from textwrap import dedent
from pathlib import Path

import streamlit as st

_ART = Path(__file__).resolve().parent / "assets" / "surreal_collage.webp"


def _art_uri() -> str:
    if not _ART.is_file():
        return ""
    return "data:image/webp;base64," + base64.b64encode(_ART.read_bytes()).decode("ascii")


CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=DM+Serif+Display:ital@0;1&display=swap');
:root {--sf-paper:#FAF7F2;--sf-white:#FFFDF9;--sf-ink:#222326;--sf-muted:#636363;
--sf-orange:#EB561C;--sf-line:#E7DFD6;--sf-blue:#203A63;--sf-gold:#CA9D54;}
html,body,.stApp,[data-testid="stAppViewContainer"] {background:var(--sf-paper)!important;color:var(--sf-ink)!important;}
[data-testid="stAppViewContainer"]{background-image:radial-gradient(circle at 84% 3%,#fff7ea 0,transparent 27%),linear-gradient(180deg,#fffdfa,var(--sf-paper) 60%)!important;}
html,body,div,p,span,label,button,input,textarea {font-family:'DM Sans',sans-serif;}
h1,h2,h3,h4{color:var(--sf-ink)!important;letter-spacing:-.025em;}
[data-testid="stMarkdownContainer"] p, [data-testid="stCaptionContainer"] {color:var(--sf-muted);}
.block-container{max-width:1540px!important;padding:1.2rem 3.1rem 5rem!important;}
[data-testid="stHeader"]{background:rgba(250,247,242,.72)!important;backdrop-filter:blur(12px);border-bottom:1px solid #eae2d7;}
[data-testid="stHeader"] *{color:var(--sf-ink)!important;}
[data-testid="stSidebar"]{background:#F6F0E8!important;border-right:1px solid #e3dace!important;}
[data-testid="stSidebar"]>div:first-child{padding-top:1.1rem;}
[data-testid="stSidebar"] h2{font-size:1.2rem!important;font-weight:800!important;}
[data-testid="stSidebar"] label{color:#424348!important;font-size:.82rem!important;font-weight:700!important;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"]{color:#74706c!important;}
[data-testid="stSidebar"] hr{border-color:var(--sf-line)!important;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.8rem;}
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,[data-testid="stTextArea"] textarea,
[data-baseweb="select"]>div{background:#FFFDF9!important;border:1px solid #ded5c9!important;border-radius:11px!important;color:#262525!important;box-shadow:0 2px 4px rgba(32,24,17,.025)!important;}
[data-testid="stTextInput"] input:focus,[data-testid="stTextArea"] textarea:focus{border-color:#ef713d!important;box-shadow:0 0 0 2px #fbdcca!important;}
input,textarea{color:#262525!important;}
[data-baseweb="select"] span,[data-baseweb="select"] svg{color:#37373a!important;fill:currentColor;}
[data-testid="stSlider"] [role="slider"]{background:#EB561C!important;}
[data-testid="stSlider"] [data-testid="stTickBarMin"],[data-testid="stSlider"] [data-testid="stTickBarMax"]{color:#585858!important;}
[data-testid="stToggle"] [role="switch"][aria-checked="true"]{background:#EA581F!important;}
button[kind="primary"],[data-testid="baseButton-primary"]{border:1px solid #db4719!important;background:#EA581F!important;color:white!important;border-radius:11px!important;font-weight:750!important;box-shadow:0 7px 17px rgba(234,88,31,.16)!important;transition:transform .16s ease,box-shadow .16s ease!important;}
button[kind="primary"]:hover,[data-testid="baseButton-primary"]:hover{background:#D84817!important;transform:translateY(-1px);box-shadow:0 10px 22px rgba(234,88,31,.2)!important;}
button[kind="secondary"],[data-testid="baseButton-secondary"],[data-testid="stDownloadButton"] button{background:#FFFCF8!important;border:1px solid #D9C9BB!important;color:#252629!important;border-radius:11px!important;font-weight:700!important;}
button[kind="secondary"]:hover,[data-testid="baseButton-secondary"]:hover{border-color:#EA581F!important;color:#CE481E!important;}
[data-testid="stMetric"],[data-testid="stAlert"],[data-testid="stExpander"],[data-testid="stVerticalBlockBorderWrapper"] > div{background:rgba(255,253,249,.82)!important;border:1px solid #E7DED5!important;border-radius:15px!important;box-shadow:0 7px 25px rgba(61,45,26,.035)!important;}
[data-testid="stMetric"]{padding:16px 18px!important;min-height:102px;}
[data-testid="stMetricLabel"] p{color:#777069!important;font-size:.82rem!important;font-weight:700!important;}
[data-testid="stMetricValue"]{font-family:'DM Serif Display',serif!important;color:#262626!important;}
[data-testid="stAlert"] p{color:#3A3A3A!important;}
[data-testid="stMarkdownContainer"] a{color:#BF461C!important;}
[data-baseweb="tab-list"]{background:rgba(255,253,249,.77)!important;border:1px solid var(--sf-line)!important;border-radius:13px!important;gap:5px;padding:5px!important;}
[data-baseweb="tab"]{border-radius:9px!important;color:#66615c!important;font-weight:700!important;}
[data-baseweb="tab"][aria-selected="true"]{background:#FFF0E4!important;color:#BE461B!important;}
[data-baseweb="tab-highlight"],[data-baseweb="tab-border"]{display:none!important;}
[data-testid="stDataFrame"]{border:1px solid #E3DAD0!important;border-radius:13px!important;overflow:hidden;}
[data-testid="stImage"] img{border-radius:12px!important;}
[data-testid="stFileUploader"]{background:rgba(255,253,249,.7)!important;border-radius:12px;}
hr{border-color:#e5dcd2!important;}
/* Hero: the illustration comes from the exact selected concept. */
.sf-hero{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.32fr);gap:14px;align-items:center;min-height:440px;margin:6px 0 12px;}
.sf-hero-copy{padding:38px 4px 38px 10px;position:relative;z-index:1;}
.sf-eyebrow{font-size:.72rem;letter-spacing:.32em;font-weight:700;color:#645c55;margin-bottom:24px;text-transform:uppercase;}
.sf-hero h1{font-family:'DM Serif Display',Georgia,serif!important;font-weight:400!important;line-height:1.04!important;letter-spacing:-.052em!important;font-size:clamp(3.1rem,5vw,5.5rem)!important;margin:0 0 23px!important;}
.sf-hero h1 em{color:var(--sf-orange);font-weight:400;}
.sf-desc{font-size:1.09rem;max-width:370px;line-height:1.65;color:#54514e!important;margin:0 0 22px;}
.sf-tags{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:22px;}
.sf-tag{font-size:.76rem;letter-spacing:.035em;color:#504d49;background:#FFF9F1;border:1px solid #eadfd0;border-radius:80px;padding:7px 11px;}
.sf-tag strong{color:#C44D20;}
.sf-art{position:relative;min-height:420px;display:flex;align-items:center;justify-content:center;overflow:visible;}
.sf-art img{width:100%;max-width:850px;height:auto;display:block;mix-blend-mode:multiply;mask-image:linear-gradient(90deg,transparent 0%,black 8%,black 93%,transparent 100%);}
.sf-art-blank{height:380px;border:1px dashed #D6C8B6;border-radius:16px;display:grid;place-items:center;color:#70645a;}
/* Small, restrained collage notes, clear section organization. */
.sf-section-title{display:flex;align-items:center;gap:13px;margin:25px 0 15px;}
.sf-section-title .sf-number{font-family:'DM Serif Display',serif;display:grid;place-items:center;width:37px;height:37px;font-size:1.1rem;background:#FFE6D3;border-radius:10px;color:#C84F25;}
.sf-section-title h2{font-family:'DM Serif Display',Georgia,serif!important;font-size:1.65rem!important;font-weight:400!important;margin:0!important;}
.sf-section-title small{display:block;margin-top:3px;color:#766F67;font-size:.8rem;}
.sf-feature-row{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin:0 0 18px;}
.sf-feature{padding:18px 18px 16px;border-radius:16px;border:1px solid rgba(40,40,40,.035);min-height:120px;display:flex;align-items:flex-start;gap:13px;}
.sf-feature:nth-child(1){background:#EBEEF4}.sf-feature:nth-child(2){background:#F9ECE3}.sf-feature:nth-child(3){background:#F0EBF3}.sf-feature:nth-child(4){background:#EAF0EB}
.sf-feature .ic{font-size:1.25rem;background:rgba(255,255,255,.55);border-radius:10px;width:43px;height:43px;display:grid;place-items:center;flex-shrink:0;}
.sf-feature strong{font-family:'DM Serif Display',serif;font-size:1.15rem;color:#262626;font-weight:400;display:block;line-height:1.2;margin:4px 0 7px;}
.sf-feature small{font-size:.75rem;color:#5b5a59;line-height:1.5;display:block;}
.sf-process,.sf-note{border:1px solid #E6DCD0;background:rgba(255,253,249,.85);border-radius:16px;padding:21px 22px;min-height:145px;}
.sf-card-eyebrow{font-size:.69rem;font-weight:800;letter-spacing:.16em;color:#CB542A;text-transform:uppercase;}
.sf-flow-line{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin:14px 0;}
.sf-node{display:inline-block;padding:7px 10px;border:1px solid #DED6CC;background:#FAF6F0;border-radius:9px;color:#343331;font-size:.76rem;font-weight:750;}
.sf-arrow{color:#CA6E41;font-size:1.1rem;}
.sf-process p,.sf-note p{color:#66605B;font-size:.83rem;line-height:1.7;margin:10px 0 0;}
.sf-note strong{font-size:.76rem;color:#A94829;letter-spacing:.09em;}
.sf-sidebar-brand{padding:17px 17px;background:#FFF9F2;border:1px solid #e6dacc;border-radius:15px;margin-bottom:7px;}
.sf-sidebar-brand strong{font:400 1.75rem 'DM Serif Display',serif;color:#242326;}
.sf-sidebar-brand strong span{color:#EB561C;}
.sf-sidebar-brand p{color:#82786e;font-size:.68rem;margin:5px 0 0;letter-spacing:.09em;text-transform:uppercase;}
.sf-footer{padding:20px 0;color:#7d766f;text-align:center;font-size:.73rem;letter-spacing:.025em;}
@media(max-width:1200px){.block-container{padding:1rem 1.6rem 4rem!important}.sf-hero{grid-template-columns:1fr 1fr;min-height:345px}.sf-art{min-height:320px}.sf-hero h1{font-size:3.6rem!important}}
@media(max-width:820px){.block-container{padding:.8rem 1rem 3rem!important}.sf-hero{grid-template-columns:1fr;gap:0}.sf-hero-copy{padding:19px 4px 8px}.sf-art{min-height:auto}.sf-art img{max-height:340px;object-fit:contain}.sf-feature-row{grid-template-columns:repeat(2,minmax(0,1fr))}.sf-hero h1{font-size:3.55rem!important}}
@media(max-width:480px){.sf-hero h1{font-size:3rem!important}.sf-feature-row{gap:8px}.sf-feature{padding:12px;gap:9px;min-height:126px}.sf-feature .ic{width:32px;height:32px;font-size:1rem}.sf-feature strong{font-size:1rem}.sf-feature small{font-size:.69rem}.sf-section-title h2{font-size:1.34rem!important}}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important;animation:none!important}}

/* ACCESSIBILITY / CONTRAST PATCH - Streamlit native widgets */
[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"] p,
[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"] span,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] span,
[data-testid="stAppViewContainer"] [data-testid="stRadio"] label p,
[data-testid="stAppViewContainer"] [data-testid="stCheckbox"] label p,
[data-testid="stAppViewContainer"] [data-testid="stToggle"] label p,
[data-testid="stAppViewContainer"] [data-testid="stFileUploader"] label p,
[data-testid="stAppViewContainer"] [data-testid="stCaptionContainer"] p {
  color: #292725 !important;
  opacity: 1 !important;
  -webkit-text-fill-color: #292725 !important;
}
[data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] > p,
[data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] > div > p {
  color: #3D3935 !important;
}
/* Keep muted captions readable without hiding inactive controls. */
[data-testid="stAppViewContainer"] [data-testid="stCaptionContainer"],
[data-testid="stAppViewContainer"] small {
  color: #58524B !important;
  opacity: 1 !important;
}
[data-testid="stSidebar"] .sf-sidebar-brand,
[data-testid="stSidebar"] .sf-sidebar-brand * {
  opacity: 1 !important;
}
[data-testid="stSidebar"] .sf-sidebar-brand strong,
[data-testid="stSidebar"] .sf-sidebar-brand strong span,
[data-testid="stSidebar"] .sf-sidebar-brand p {
  -webkit-text-fill-color: initial !important;
}
[data-testid="stSidebar"] .sf-sidebar-brand strong {
  color: #1D1D1D !important;
  font-size: 1.8rem !important;
  text-shadow: none !important;
}
[data-testid="stSidebar"] .sf-sidebar-brand strong span {
  color: #D9531D !important;
}
[data-testid="stSidebar"] .sf-sidebar-brand p {
  color: #554C43 !important;
  font-weight: 700 !important;
}
/* Native dropdowns must not inherit dark Streamlit theme text. */
[data-baseweb="select"] [role="combobox"],
[data-baseweb="select"] [role="combobox"] *,
[data-baseweb="select"] [data-testid="stSelectboxVirtualDropdown"] *,
[data-baseweb="popover"] [role="listbox"],
[data-baseweb="popover"] [role="option"] {
  color: #232323 !important;
  -webkit-text-fill-color: #232323 !important;
  opacity: 1 !important;
}
[data-baseweb="select"] [role="combobox"],
[data-baseweb="select"] > div {
  background-color: #FFFDF9 !important;
  color: #232323 !important;
}
[data-testid="stNumberInput"] input,
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea {
  background-color: #FFFDF9 !important;
  color: #232323 !important;
  -webkit-text-fill-color: #232323 !important;
  opacity: 1 !important;
}
[data-testid="stAppViewContainer"] button[role="tab"],
[data-testid="stAppViewContainer"] button[role="tab"] *,
[data-testid="stAppViewContainer"] [data-baseweb="tab"] {
  color: #484039 !important;
  -webkit-text-fill-color: #484039 !important;
  opacity: 1 !important;
}
[data-testid="stAppViewContainer"] button[role="tab"][aria-selected="true"],
[data-testid="stAppViewContainer"] button[role="tab"][aria-selected="true"] * {
  color: #A83D15 !important;
  -webkit-text-fill-color: #A83D15 !important;
}
[data-testid="stAppViewContainer"] button[kind="primary"],
[data-testid="stAppViewContainer"] button[kind="primary"] *,
[data-testid="stAppViewContainer"] [data-testid="baseButton-primary"],
[data-testid="stAppViewContainer"] [data-testid="baseButton-primary"] * {
  color: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
}
[data-testid="stAppViewContainer"] [data-testid="stRadio"] label,
[data-testid="stAppViewContainer"] [data-testid="stRadio"] label * {
  color: #292725 !important;
  -webkit-text-fill-color: #292725 !important;
  opacity: 1 !important;
}
/* Restore semantic info/warning/success text and clear focus indicators. */
[data-testid="stAppViewContainer"] :is(button,input,textarea,[role="combobox"]):focus-visible {
  outline: 2px solid #B9471B !important;
  outline-offset: 2px;
}
/* The st.sidebar uses a narrow viewport; avoid oversized disabled-looking fields. */
[data-testid="stSidebar"] [data-baseweb="select"] > div {
  background: #FFFDF9 !important;
}

/* SYNFORGE CONTRAST HOTFIX — all modalities use the same native widgets. */
:root { color-scheme: light !important; }
.stApp, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {
  color-scheme: light !important;
}
/* Clear dark select fields, the selected value, and arrows in sidebar/main content. */
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
[data-testid="stSelectbox"] [role="combobox"],
[data-testid="stMultiSelect"] [role="combobox"] {
  background-color:#FFFCF7 !important;
  border-color:#B7A99A !important;
  color:#1C2025 !important;
  -webkit-text-fill-color:#1C2025 !important;
  opacity:1 !important;
}
[data-baseweb="select"] [role="combobox"] *,
[data-baseweb="select"] [data-baseweb="single-value"],
[data-baseweb="select"] [data-baseweb="single-value"] *,
[data-baseweb="select"] [data-baseweb="tag"] *,
[data-baseweb="select"] [data-baseweb="select-arrow"],
[data-baseweb="select"] svg {
  color:#1C2025 !important;
  fill:currentColor !important;
  -webkit-text-fill-color:#1C2025 !important;
  opacity:1 !important;
}
/* Popups are mounted outside the sidebar, so style the portal too. */
[data-baseweb="popover"] [role="listbox"],
[data-baseweb="popover"] [role="option"],
[data-baseweb="popover"] [role="option"] *,
[data-baseweb="menu"],
[data-baseweb="menu"] li,
[data-baseweb="menu"] li * {
  background-color:#FFFCF7 !important;
  color:#1C2025 !important;
  -webkit-text-fill-color:#1C2025 !important;
  opacity:1 !important;
}
[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] [role="option"][aria-selected="true"],
[data-baseweb="menu"] li:hover,
[data-baseweb="menu"] li[aria-selected="true"] {
  background-color:#FCE5D7 !important;
}
/* Labels, descriptions, and radio choices (audio, image, text and critic tabs). */
[data-testid="stWidgetLabel"],
[data-testid="stWidgetLabel"] *,
[data-testid="stRadio"] label,
[data-testid="stRadio"] label *,
[data-testid="stCheckbox"] label,
[data-testid="stCheckbox"] label *,
[data-testid="stToggle"] label,
[data-testid="stToggle"] label *,
[data-testid="stFileUploader"] label,
[data-testid="stFileUploader"] label * {
  color:#24272B !important;
  -webkit-text-fill-color:#24272B !important;
  opacity:1 !important;
}
[data-testid="stAppViewContainer"] [data-testid="stCaptionContainer"],
[data-testid="stAppViewContainer"] [data-testid="stCaptionContainer"] * {
  color:#55514D !important;
  -webkit-text-fill-color:#55514D !important;
  opacity:1 !important;
}
/* Streamlit's alert content was dark on navy in user's screenshot. */
[data-testid="stAlert"],
[data-testid="stAlert"] > div,
[data-testid="stAlert"] [data-baseweb="notification"] {
  background-color:#FFF4E9 !important;
  border-color:#E4B89D !important;
  color:#422C21 !important;
}
[data-testid="stAlert"] p,
[data-testid="stAlert"] span,
[data-testid="stAlert"] li,
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] *,
[data-testid="stAlert"] svg {
  color:#422C21 !important;
  -webkit-text-fill-color:#422C21 !important;
  opacity:1 !important;
}
/* Number inputs: spin buttons can remain dark, keep their glyphs white. */
[data-testid="stNumberInput"] input {
  background:#FFFCF7 !important;
  color:#17191D !important;
  -webkit-text-fill-color:#17191D !important;
}
[data-testid="stNumberInput"] button {
  background:#35312E !important;
  color:#FFFFFF !important;
}
[data-testid="stNumberInput"] button svg {
  color:#FFFFFF !important;
  fill:currentColor !important;
}
/* Readable native input contents and placeholders. */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stDateInput"] input {
  background:#FFFCF7 !important;
  color:#17191D !important;
  -webkit-text-fill-color:#17191D !important;
}
[data-testid="stTextInput"] input::placeholder,
[data-testid="stTextArea"] textarea::placeholder {
  color:#66615A !important;
  opacity:1 !important;
}
/* Selected and unselected tab captions both remain legible. */
[data-testid="stTabs"] button[role="tab"],
[data-testid="stTabs"] button[role="tab"] * {
  color:#47413C !important;
  -webkit-text-fill-color:#47413C !important;
  opacity:1 !important;
}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"],
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] * {
  color:#B4441C !important;
  -webkit-text-fill-color:#B4441C !important;
}
/* Data grids get a legible light surface; no dark theme overrides. */
[data-testid="stDataFrame"],
[data-testid="stTable"] {
  background:#FFFFFF !important;
  color:#1F2328 !important;
}
/* Disabled widgets stay distinct yet readable. */
[data-testid="stAppViewContainer"] :is(input,textarea,[role="combobox"]):disabled,
[data-testid="stSidebar"] :is(input,textarea,[role="combobox"]):disabled {
  opacity:.7 !important;
}

</style>
"""


def _render_html(markup: str) -> None:
    """Render HTML at column zero, avoiding Markdown indented code blocks."""
    st.markdown(dedent(markup).strip(), unsafe_allow_html=True)


def apply_theme() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero() -> None:
    image = _art_uri()
    art_html = (
        f'<img src="{image}" alt="Surreal collage of classical sculpture, mountains and an automotive bridge"/>'
        if image else '<div class="sf-art-blank">Place surreal_collage.webp in ui/assets/</div>'
    )
    _render_html(f'''<div class="sf-hero">
      <div class="sf-hero-copy">
        <div class="sf-eyebrow">Synthetic Data Studio</div>
        <h1>Synthetic Data<br><em>Engineered.</em></h1>
        <p class="sf-desc">Generate · Evaluate · Curate<br>High-quality multimodal data with multi-agent intelligence.</p>
        <div class="sf-tags"><span class="sf-tag"><strong>01</strong> Multi-agent</span>
        <span class="sf-tag"><strong>02</strong> Text · Image · Audio</span></div>
      </div><div class="sf-art">{art_html}</div>
    </div>''')
    _render_html('''<div class="sf-feature-row" aria-label="SynForge capabilities">
    <div class="sf-feature"><span class="ic">▤</span><div><strong>Text Studio</strong><small>Generate domain-specific text datasets.</small></div></div>
    <div class="sf-feature"><span class="ic">▧</span><div><strong>Image Studio</strong><small>Create synthetic images with diffusion.</small></div></div>
    <div class="sf-feature"><span class="ic">◖</span><div><strong>Audio Studio</strong><small>Synthesize speech and datasets.</small></div></div>
    <div class="sf-feature"><span class="ic">◇</span><div><strong>Quality Critic</strong><small>Evaluate, filter, and improve data.</small></div></div>
    </div>''')


def sidebar_brand() -> None:
    _render_html('''<div class="sf-sidebar-brand"><strong>SynForge<span>.</span></strong>
    <p>Multi-Agent Data Studio · Control Room</p></div>''')


def section(title: str, subtitle: str = "", number: str = "01") -> None:
    _render_html(f'''<div class="sf-section-title"><span class="sf-number">{html.escape(str(number))}</span>
    <div><h2>{html.escape(str(title))}</h2><small>{html.escape(str(subtitle))}</small></div></div>''')


def process_card() -> None:
    _render_html('''<div class="sf-process"><div class="sf-card-eyebrow">Multi-Agent Generation Pipeline</div>
    <div class="sf-flow-line"><span class="sf-node">Seed</span><span class="sf-arrow">→</span><span class="sf-node">Generator</span>
    <span class="sf-arrow">→</span><span class="sf-node">Critic</span><span class="sf-arrow">→</span>
    <span class="sf-node">Verifier</span><span class="sf-arrow">→</span><span class="sf-node">Curator</span></div>
    <p>Generation, revision and export depend on the selected pipeline mode.</p></div>''')


def verification_card() -> None:
    _render_html('''<div class="sf-note"><strong>QUALITY IS NOT THE SAME AS ACCURACY</strong>
    <p>Critic scores describe model or file-level evaluation; factual claims need independently reviewed reference evidence.
    Unverified outputs remain labeled.</p></div>''')


def footer() -> None:
    _render_html('''<div class="sf-footer">SYNFORGE · MULTIMODAL DATA GENERATION · HUMAN-READABLE EXPORTS · RESEARCH PROTOTYPE</div>''')
