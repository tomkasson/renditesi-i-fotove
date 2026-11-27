"""Korniza e aplikacionit në stilin e ArcGIS Pro.

- Lart: ribbon-i, me skedat (Projekti · Skano · Personat · Databaza · Rendit · Pema) dhe poshtë tyre grupet e komandave
  të faqes së hapur (ikona sipër, emri poshtë, emri i grupit në fund).
- Majtas: paneli "Përmbajtja" (projekti i hapur, personat me emër).
- Në mes: faqja.
- Djathtas: paneli "Detajet" (personi i zgjedhur, ose përmbledhja e skanimit).
- Poshtë: shiriti i gjendjes.

Komandat e ribbon-it nuk dublojnë logjikën: vendosin një shenjë te session_state (p.sh. `cmd_scan`) që faqja e lexon,
ose janë vetë widget-et e faqes (p.sh. `pview`), që faqja i lexon nga session_state.
"""
import os
import time

import streamlit as st

import ui

_LOADED = time.time()
ss = st.session_state

TABS = [("skano", "Skano"), ("personat", "Personat"), ("databaza", "Databaza"), ("rendit", "Rendit"), ("pema", "Pema")]

CSS = """<style>
:root{--k-bg:#FFFFFF;--k-pane:#FFFFFF;--k-border:#D4D4D4;--k-blue:#007AC2;--k-hover:#E8F2F9;--k-tabs:#F3F3F3}
@media (prefers-color-scheme: dark){:root{--k-bg:#2B2B2B;--k-pane:#262626;--k-border:#474747;--k-blue:#009AF2;
  --k-hover:#383838;--k-tabs:#202020}}
/* ---------- faqja: pa hapësira të mëdha, si program desktopi ---------- */
[data-testid='stMainBlockContainer']{padding:.4rem 1rem 2.6rem 1rem;max-width:100%}
header[data-testid='stHeader']{display:none}
/* ---------- ribbon-i ---------- */
.st-key-rb{border-bottom:1px solid var(--k-border);margin:0 -1rem .25rem -1rem;padding:0 1rem .15rem 1rem;
  background:var(--k-bg)}
.st-key-rb_tabs{gap:.1rem!important}
.st-key-rb_tabs button{border-radius:0!important;border:none!important;border-bottom:2px solid transparent!important;
  padding:.15rem .9rem!important;min-height:2rem}
.st-key-rb_tabs button p{font-size:.9rem}
[class*='st-key-rb_tab_on'] button{border-bottom:2px solid var(--k-blue)!important;font-weight:600}
[class*='st-key-rb_tab_on'] button p{font-weight:600}
.st-key-rb_tab_project button{background:var(--k-blue)!important;color:#fff!important}
.st-key-rb_tab_project button p{color:#fff!important}
.st-key-rb_cmds{gap:0!important;align-items:stretch!important;min-height:5.3rem}
[class*='st-key-rb_g_']{border-right:1px solid var(--k-border);padding:.15rem .55rem 0 .55rem;gap:.1rem!important}
[class*='st-key-rb_g_'] [data-testid='stCaptionContainer']{text-align:center;font-size:.72rem;opacity:.75}
[class*='st-key-rb_g_'] button[kind='tertiary'],[class*='st-key-rb_g_'] button[kind='secondary']{min-height:3.6rem;
  min-width:4.2rem;padding:.2rem .45rem!important;border:none!important;background:transparent}
[class*='st-key-rb_g_'] button:hover{background:var(--k-hover)!important}
[class*='st-key-rb_g_'] button span[data-has-shortcut]{flex-direction:column;gap:.15rem}
[class*='st-key-rb_g_'] button [data-testid='stIconMaterial']{font-size:1.6rem;color:var(--k-blue)}
[class*='st-key-rb_g_'] button p{font-size:.78rem;line-height:1.1}
[class*='st-key-rb_g_'] [data-testid='stButtonGroup'] p,[class*='st-key-rb_g_'] label p{font-size:.8rem}
/* ---------- panelet anash ---------- */
.st-key-pane_left,.st-key-pane_right{background:var(--k-pane);border:1px solid
  var(--k-border);border-radius:4px;padding:.55rem .6rem;min-height:78vh;gap:.35rem!important}
.st-key-pane_left h5,.st-key-pane_right h5{font-size:.8rem;text-transform:uppercase;letter-spacing:.04em;opacity:.8;
  margin:0;padding:0}
[class*='st-key-pl_p_'] button{justify-content:flex-start;padding:.05rem .3rem!important;min-height:1.6rem}
[class*='st-key-pl_p_'] button>div,[class*='st-key-pl_p_'] button span[data-has-shortcut]{justify-content:flex-start;width:100%}
[class*='st-key-pl_p_'] button p{font-size:.85rem}
[class*='st-key-pl_row_']{gap:.3rem!important}
/* ---------- shiriti i gjendjes ---------- */
.st-key-statusbar{position:fixed;bottom:0;left:0;right:0;z-index:99;background:var(--k-bg);
  border-top:1px solid var(--k-border);padding:.18rem 1rem;gap:1.4rem!important}
.st-key-statusbar{min-height:1.7rem;align-items:center!important}
.st-key-statusbar>div{height:auto!important;width:auto!important}
.st-key-statusbar p{font-size:.76rem;margin:0;white-space:nowrap}
</style>"""


def _go(page):
    st.switch_page(ui.PAGES[page])


def _project():
    """Skeda blu "Projekti": kthehu te faqja e fillimit (skanimet e fundit, fillo një të ri)."""
    ss.start_done = False
    ss.records, ss.groups = None, None
    ss.pop("sel_person", None)


def _flag(name):
    ss[name] = True


def _toggle(key):
    ss[key] = not ss.get(key, True)


def _btn(c, label, icon, key, help=None, on_click=None, args=(), disabled=False):
    return c.button(label, icon=icon, key=key, help=help, on_click=on_click, args=args, disabled=disabled,
                    type="tertiary")


def _group(row, key, title):
    g = row.container(key=f"rb_g_{key}", gap=None, width="content")
    inner = g.container(horizontal=True, gap=None, vertical_alignment="top")
    return g, inner, title


def _end(g, title):
    g.caption(title)


def ribbon(page):
    """Skedat dhe komandat e faqes së hapur."""
    st.html(CSS)
    with st.container(key="rb", gap=None):
        tabs = st.container(horizontal=True, key="rb_tabs", vertical_alignment="center")
        tabs.button("Projekti", key="rb_tab_project", on_click=_project,
                    help="Faqja e fillimit: skanimet e fundit dhe fillo një të ri")
        for p, label in TABS:
            k = f"rb_tab_on_{p}" if p == page else f"rb_tab_{p}"
            if tabs.button(label, key=k, type="tertiary") and p != page:
                _go(p)
        row = st.container(horizontal=True, key="rb_cmds", gap=None, vertical_alignment="top")
        COMMANDS.get(page, lambda r: None)(row)
        _panes_group(row)


def _panes_group(row):
    g, c, t = _group(row, "pamja", "Panelet")
    _btn(c, "Përmbajtja", ":material/left_panel_open:" if not ss.get("pane_left", True) else ":material/left_panel_close:",
         "rb_pl", "Shfaq/fshih panelin majtas", on_click=_toggle, args=("pane_left",))
    _btn(c, "Detajet", ":material/right_panel_open:" if not ss.get("pane_right", True) else ":material/right_panel_close:",
         "rb_pr", "Shfaq/fshih panelin djathtas", on_click=_toggle, args=("pane_right",))
    _end(g, t)


# ---------- komandat e çdo skede ----------
def _cmd_skano(row):
    sources, out_dir, bad = ui.scan_context()
    g, c, t = _group(row, "burimi", "Burimi")
    _btn(c, "Shto dosje", ":material/create_new_folder:", "rb_add", "Shto një dosje me foto", on_click=ui.add_source)
    _btn(c, "Gjithë PC-ja", ":material/computer:", "rb_pc", "Dosja jote e përdoruesit + disqet e tjera",
         on_click=ui.whole_pc)
    _end(g, t)
    g, c, t = _group(row, "dalja", "Dalja")
    _btn(c, "Dosja e daljes", ":material/drive_file_move:", "rb_out", f"Ku dalin fotot e renditura: {out_dir}",
         on_click=ui.pick_out)
    _end(g, t)
    g, c, t = _group(row, "analiza", "Analiza")
    _btn(c, "Skano", ":material/play_circle:", "rb_scan", "Skano dhe analizo dosjet", on_click=_flag,
         args=("cmd_scan",), disabled=not sources or bool(bad))
    _end(g, t)
    g, c, t = _group(row, "projekti", "Projekti")
    _btn(c, "Skanimet e fundit", ":material/history:", "rb_hist", "Faqja e fillimit me skanimet e ruajtura",
         on_click=_project)
    _end(g, t)


def _cmd_personat(row):
    g, c, t = _group(row, "ppamja", "Pamja")
    if ss.get("pview") not in (ui.VIEW_GRID, ui.VIEW_DB, ui.VIEW_CARDS):
        ss.pview = ui.VIEW_GRID
    c.segmented_control("Pamja", [ui.VIEW_GRID, ui.VIEW_DB, ui.VIEW_CARDS], key="pview", required=True,
                        persist_state="session", label_visibility="collapsed")
    _end(g, t)
    g, c, t = _group(row, "pfiltri", "Filtro")
    c.toggle("Vetëm pa emër", key="only_unnamed", persist_state="session",
             help="Fshih personat që i ke emërtuar, që të shohësh vetëm ata që mbeten.")
    _end(g, t)
    g, c, t = _group(row, "pvep", "Veprime")
    _btn(c, "Fotot pa vend", ":material/inventory_2:", "rb_inbox", "Fytyrat që i hoqe nga një person",
         on_click=_flag, args=("cmd_inbox",), disabled=not ss.get("groups"))
    _btn(c, "Shto person", ":material/person_add:", "rb_addp", "Shto dikë (edhe pa foto) te Databaza",
         on_click=_flag, args=("cmd_addperson",))
    _end(g, t)


def _cmd_databaza(row):
    g, c, t = _group(row, "dvep", "Personat")
    _btn(c, "Shto person", ":material/person_add:", "rb_addp", "Shto dikë të ri (edhe pa foto), me një lidhje te pema",
         on_click=_flag, args=("cmd_addperson",))
    _end(g, t)


def _cmd_rendit(row):
    _, out_dir, _ = ui.scan_context()
    g, c, t = _group(row, "rvep", "Renditja")
    _btn(c, "Kopjo", ":material/play_circle:", "rb_copy", "Kopjo (ose zhvendos) fotot sipas zgjedhjeve",
         on_click=_flag, args=("cmd_copy",))
    _btn(c, "Raporti", ":material/description:", "rb_report", "Raporti pa kopjuar asgjë", on_click=_flag,
         args=("cmd_report",))
    _end(g, t)
    g, c, t = _group(row, "rdalja", "Dalja")
    _btn(c, "Hap dosjen", ":material/folder_open:", "rb_open_out", out_dir, on_click=ui.open_file, args=(out_dir,),
         disabled=not (out_dir and os.path.isdir(out_dir)))
    _btn(c, "Ndrysho", ":material/drive_file_move:", "rb_out", "Zgjidh dosjen e daljes", on_click=ui.pick_out)
    _end(g, t)


def _cmd_pema(row):
    g, c, t = _group(row, "plidh", "Lidhjet")
    _btn(c, "Shto lidhje", ":material/add_link:", "rb_link", "Familje, shok, shkollë, punë", on_click=_flag,
         args=("cmd_link",))
    _btn(c, "Shto person", ":material/person_add:", "rb_addp", "Shto dikë që s'del në foto (te Databaza)",
         on_click=_flag, args=("cmd_addperson",))
    _end(g, t)


COMMANDS = {"skano": _cmd_skano, "personat": _cmd_personat, "databaza": _cmd_databaza, "rendit": _cmd_rendit,
            "pema": _cmd_pema}


# ---------- paneli majtas: Përmbajtja ----------
def _ready():
    """Personat janë përgatitur për skanimin e hapur (pa i rillogaritur këtu: kjo bëhet te faqet)."""
    return bool(ss.get("groups")) and ss.get("people_for") == id(ss.groups) and "owner" in ss


def _select(r):
    ss.sel_person = r
    ss.pane_right = True


def contents_pane():
    with st.container(key="pane_left", gap="small"):
        st.caption("**PËRMBAJTJA**")
        recs = ss.get("records")
        info = ss.get("scan_from_hist") or {}
        sources, out_dir, _ = ui.scan_context()
        st.markdown(":material/photo_library: **Projekti**")
        if recs is None:
            st.caption("Asnjë skanim i hapur.")
        else:
            st.caption(" · ".join(sources[:3]) + (f" +{len(sources) - 3}" if len(sources) > 3 else "")
                       + (f"  \n{info['koha']}" if info.get("koha") else ""))
        st.markdown(":material/drive_file_move: **Dalja**")
        st.caption(out_dir.replace("\\", "\\\\") or "—")
        if not ss.get("groups"):
            return
        st.markdown(":material/groups: **Personat me emër**")
        if not _ready():
            st.caption("Hap faqen **Personat** që të dalin këtu.")
            return
        cnt = ss.get("pcount") or {}
        named = {}
        for g in ss.groups:
            r = ui.root(g["id"])
            n = ss.names.get(r, "").strip()
            if n and r not in (ss.get("hidden") or set()):
                named[r] = n
        if not named:
            st.caption("Ende asnjë. Shkruaj emrat te Personat.")
            return
        q = st.text_input("Filtro", key="pl_q", placeholder="Filtro...", icon=":material/search:",
                          label_visibility="collapsed")
        t = q.strip().casefold()
        rows = sorted((r for r, n in named.items() if not t or t in n.casefold()), key=lambda r: -cnt.get(r, 0))
        n_show = ss.get("pl_n", 40)
        for r in rows[:n_show]:
            on = ss.get("sel_person") == r
            st.button(f"{named[r]}  ·  {cnt.get(r, 0)}", key=f"pl_p_{r}", type="secondary" if on else "tertiary",
                      on_click=_select, args=(r,), width="stretch", icon=":material/person:")
        if len(rows) > n_show:
            st.button(f"Edhe {len(rows) - n_show}", key="pl_more", type="tertiary", icon=":material/expand_more:",
                      on_click=lambda: ss.update(pl_n=n_show + 40))


# ---------- paneli djathtas: Detajet ----------
def details_pane():
    with st.container(key="pane_right", gap="small"):
        st.caption("**DETAJET**")
        r = ss.get("sel_person")
        if r is not None and _ready() and r in {ui.root(g["id"]) for g in ss.groups}:
            name = ss.names.get(r, "").strip()
            c = ui.cover(r)
            if c:
                t = ui.ai.face_thumb(*c, size=200, square=True)
                if t:
                    st.image(t, width="stretch")
            n = len(ui.person_paths(r))
            st.markdown(f"**{ui.plabel(r)}**")
            st.caption(f"{n} foto · {len(ui.members(r))} pjesë")
            if st.button("Të gjitha fotot", icon=":material/photo_library:", key="pr_all", width="stretch"):
                ss.dlg_n = ui.DLG_N
                ui.show_all_dialog(r)
            if st.button("Gjej të tjera", icon=":material/person_search:", key="pr_find", width="stretch"):
                ss.find_n = 25
                ui.find_dialog(r)
            if st.button("Eksporto fotot", icon=":material/ios_share:", key="pr_exp", width="stretch"):
                ui.export_person(r)
            if name and st.button("Shiko te Pema", icon=":material/account_tree:", key="pr_tree", width="stretch"):
                ss.pema_qendra = name
                _go("pema")
            st.button("Hiqe zgjedhjen", icon=":material/close:", key="pr_x", type="tertiary",
                      on_click=lambda: ss.pop("sel_person", None))
            return
        recs = ss.get("records")
        if not recs:
            st.caption("Zgjidh një skanim (skeda **Projekti**) ose skano dosjet e tua. Pastaj këtu dalin detajet e "
                       "personit që zgjedh majtas.")
            return
        st.metric("Skedarë", f"{len(recs):,}".replace(",", " "))
        st.metric("Video", f"{sum(r['kind'] == 'video' for r in recs):,}".replace(",", " "))
        if _ready():
            persons = ui.visible(sorted({ui.root(g['id']) for g in ss.groups}))
            st.metric("Persona", f"{len(persons):,}".replace(",", " "),
                      delta=f"{sum(1 for r in persons if ss.names.get(r, '').strip())} me emër", delta_color="off",
                      delta_arrow="off")
        st.caption("Kliko një person te **Përmbajtja** për detajet e tij.")


# ---------- shiriti i gjendjes ----------
def status_bar():
    recs = ss.get("records")
    with st.container(key="statusbar", horizontal=True, vertical_alignment="center"):
        if recs:
            st.caption(f":material/photo_library: {len(recs):,} skedarë".replace(",", " "))
            if _ready():
                n = len({ui.root(g['id']) for g in ss.groups})
                st.caption(f":material/groups: {n:,} persona".replace(",", " "))
        else:
            st.caption(":material/info: Asnjë skanim i hapur")
        _, out_dir, _ = ui.scan_context()
        st.caption(f":material/drive_file_move: {out_dir}".replace("\\", "\\\\"))
        st.caption(":material/lock: Gjithçka lokale · origjinalet nuk preken")


def layout(nav):
    """Korniza rreth faqes: ribbon, panelet anash (para faqes: faqet mund të ndalen me st.stop) dhe faqja në mes."""
    page = nav.url_path or "skano"
    if ss.get("groups") and not _ready():  # herën e parë pas hapjes së skanimit: panelet duan personat
        ui.prepare_people()
    ribbon(page)
    left_on, right_on = ss.get("pane_left", True), ss.get("pane_right", True)
    widths = ([1.05] if left_on else []) + [4.6] + ([1.15] if right_on else [])
    cols = st.columns(widths, gap="small")
    i = 0
    if left_on:
        with cols[0]:
            contents_pane()
        i = 1
    if right_on:
        with cols[-1]:
            details_pane()
    status_bar()
    ss.panes_on = int(left_on) + int(right_on)
    with cols[i]:
        nav.run()
