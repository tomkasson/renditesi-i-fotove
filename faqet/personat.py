"""Faqja · Personat: kush janë fytyrat e gjetura.

Skedat:
- "Për t'u emërtuar": radha e pyetjeve "kush është ky?" (sugjerimet nga fytyrat).
- "Të gjithë": rrjeta e kartave.
- "Tabela": ish-Databaza, me kartën e plotë djathtas.
- "Pa foto": personat e shtuar me dorë, vetëm te pema.
"""
import streamlit as st

import ui
from ui import ss

ai = ui.ai
try:
    import databaza_pjeset as dbp

    dbp = ui.fresh(dbp)
except Exception:  # pema mungon: pa skedën "Pa foto"
    dbp = None

HELP = """
- **Për t'u emërtuar**: AI-ja të pyet "kush është ky?" për personat pa emër që i ngjajnë dikujt që njeh.
  **Po** i bashkon, **Jo** nuk e sugjeron më, **Dikush tjetër** i jep një emër tjetër.
- **Të gjithë**: shkruaj emrin te karta. I njëjti emër te dy karta i bashkon. Zgjidh disa karta për t'i caktuar
  njëherësh. Te **⋯**: gjej të ngjashëm, grupet e bashkuara, eksporto, pema, fshihe.
- **Tabela**: të gjithë në një tabelë; kliko një rresht për kartën e plotë djathtas.
- **Pa foto**: personat që i shtove me dorë (p.sh. stërgjyshërit), vetëm te pema.
- Emrat ruhen vetë dhe njihen në çdo skanim tjetër.
"""

if not ss.get("records") and ss.get("pview") != ui.VIEW_NOPHOTO:
    ui.header("Personat", "Këtu i jep emër fytyrave që gjen AI-ja.", ":material/groups:")
    ui.no_scan_yet("Personat dalin pasi të skanosh (me opsionin **Personat (AI)**), ose pasi të hapësh një projekt "
                   "të ruajtur.")
    if dbp is not None and st.button("Personat pa foto (vetëm te pema)", icon=":material/person_off:",
                                     type="tertiary", key="p_nophoto_only"):
        ss.pview = ui.VIEW_NOPHOTO
        st.rerun()
    st.stop()

groups = ss.get("groups") if ss.get("records") else None
persons = ui.visible(ui.prepare_people()) if groups else []  # pa ata që u fshehën ("nuk e njoh")
n_named = sum(1 for r in persons if ss.names.get(r, "").strip())
ui.shown_persons(persons)  # ss.shown_set: kujt i propozohen fytyrat e hequra (dhe kush merr dosje te Rendit)

# ----- koka: titulli + përparimi -----
h1, h2 = st.columns([3, 2], vertical_alignment="bottom")
with h1:
    st.markdown("### :material/groups: Personat")
    st.caption(f"{n_named:,} nga {len(persons):,} kanë emër".replace(",", " ") if persons
               else "Ky projekt nuk ka persona me foto.")
if persons:
    h2.progress(n_named / max(1, len(persons)))

if persons and not n_named:  # herën e parë: tre hapa të shkurtër, në vend të një muri me ndihmë
    with st.container(border=True):
        st.markdown("**:material/waving_hand: Si fillohet**")
        s1, s2, s3 = st.columns(3)
        s1.caption("**1 · Jep disa emra.** Te **Të gjithë**, shkruaj emrin te kartat e njerëzve që njeh, nga më të "
                   "shpeshtët.")
        s2.caption("**2 · Përgjigju pyetjeve.** Te **Për t'u emërtuar**, AI-ja të pyet për të tjerët që u ngjajnë: "
                   "**Po** ose **Jo**.")
        s3.caption("**3 · Rendit.** Te faqja **Rendit**, çdo person me emër merr dosjen e vet.")

if persons and (ss.get("_sug_cache") or {}).get("sig", (None,))[0] != id(groups):  # herën e parë: mijëra fytyra
    with st.spinner("Po krahasoj fytyrat me personat që njeh (vetëm herën e parë)..."):
        queue = ui.naming_queue(persons)
else:
    queue = ui.naming_queue(persons) if persons else []
n_nophoto = dbp.nophoto_count() if dbp is not None else 0
tabs = [ui.VIEW_SUG, ui.VIEW_GRID, ui.VIEW_DB] if persons else []
if dbp is not None:
    tabs.append(ui.VIEW_NOPHOTO)
labels = {ui.VIEW_SUG: f"Për t'u emërtuar · {len(queue)}", ui.VIEW_GRID: "Të gjithë", ui.VIEW_DB: "Tabela",
          ui.VIEW_NOPHOTO: f"Pa foto · {n_nophoto}"}
icons = {ui.VIEW_SUG: ":material/help: ", ui.VIEW_GRID: ":material/grid_view: ", ui.VIEW_DB: ":material/table_rows: ",
         ui.VIEW_NOPHOTO: ":material/person_off: "}
if ss.get("pview") not in tabs:  # vlerat e vjetra ("Rrjeta", "Databaza"...) ose skeda që s'ka këtu
    ss.pview = ui.VIEW_SUG if queue else (ui.VIEW_GRID if persons else ui.VIEW_NOPHOTO)

# ----- skedat + veprimet e faqes -----
t1, t2 = st.columns([4, 2.2], vertical_alignment="center")
view = t1.segmented_control("Pamja", tabs, key="pview", required=True, persist_state="session",
                            format_func=lambda v: icons[v] + labels[v], label_visibility="collapsed")
act = t2.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small")
lost = ui.homeless() if persons else []
if persons and act.button(f"Fotot pa vend · {len(lost)}", icon=":material/inventory_2:", key="inbox_open",
                          disabled=not lost, help="Fytyrat që i hoqe nga një person. AI-ja propozon kujt mund t'i "
                                                  "përkasin; deri atëherë shkojnë te 'Të tjerë'."):
    ss.inbox_n = 48
    ui.inbox_dialog()
if dbp is not None and act.button("Shto person", icon=":material/person_add:", key="db_add",
                                  help="Shto dikë të ri (edhe pa foto), me një lidhje te pema"):
    dbp.add_person_dialog()
with act.popover("", icon=":material/help:", help="Si funksionon?"):
    st.markdown(HELP)

# ----- filtrat (Të gjithë / Tabela): kërkimi, sa foto ka, me/pa emër -----
PRESETS_N = {"1": (1, 1), "2": (2, 2), "3–5": (3, 5), "6–20": (6, 20), "21+": (21, None)}
nphotos = ss.get("pcount") or {}


def _set_range(lo, hi):
    ss.ph_lo, ss.ph_hi = lo, hi


def _in(r, lo, hi):
    n = nphotos.get(r, 0)
    return n >= lo and (hi is None or n <= hi)


q = ""
pool = []
if view in (ui.VIEW_GRID, ui.VIEW_DB, ui.VIEW_NOPHOTO):
    f1, f2 = st.columns([1.6, 4.4], vertical_alignment="center")
    q = f1.text_input("Kërko", key="people_q", placeholder="Kërko emrin...", icon=":material/search:",
                      label_visibility="collapsed")
if view in (ui.VIEW_GRID, ui.VIEW_DB):
    if not isinstance(ss.get("ph_lo"), int) or ss.ph_lo < 1:
        ss.ph_lo = 1
    ss.setdefault("ph_hi", None)  # bosh = pa kufi
    if ss.get("ph_hi") is not None and (not isinstance(ss.ph_hi, int) or ss.ph_hi < ss.ph_lo):
        ss.ph_hi = None
    if ss.pop("only_unnamed", False):  # filtri i vjetër "Vetëm pa emër"
        ss.pnames = ["Pa emër"]
    ss.setdefault("pnames", ["Me emër", "Pa emër"])
    lo, hi = ss.ph_lo, ss.ph_hi
    row = f2.container(horizontal=True, vertical_alignment="center", gap="small")
    row.caption("Foto:")
    row.button("Të gjitha", key="ph_all", on_click=_set_range, args=(1, None),
               type="primary" if (lo, hi) == (1, None) else "secondary")
    for lbl, (a_, b_) in PRESETS_N.items():
        row.button(lbl, key=f"ph_pre_{lbl}", on_click=_set_range, args=(a_, b_),
                   type="primary" if (lo, hi) == (a_, b_) else "secondary",
                   help=f"{sum(1 for r in persons if _in(r, a_, b_))} persona me {lbl} foto")
    custom = (lo, hi) != (1, None) and (lo, hi) not in PRESETS_N.values()
    with row.popover("nga … deri …", type="primary" if custom else "secondary"):
        maxn = max([nphotos.get(r, 0) for r in persons] or [1])
        st.number_input("nga", min_value=1, step=1, key="ph_lo", persist_state="session",
                        help="Sa foto ka së paku personi")
        st.number_input("deri", min_value=1, step=1, key="ph_hi", persist_state="session",
                        placeholder=f"pa kufi ({maxn})", help="Sa foto ka së shumti personi (bosh = pa kufi)")
    row.pills("Emri", ["Me emër", "Pa emër"], selection_mode="multi", key="pnames", persist_state="session",
              label_visibility="collapsed")
    lo, hi = ss.ph_lo, ss.ph_hi
    want = set(ss.get("pnames") or [])
    t = q.strip().casefold()

    def keep(r):
        name = ss.names.get(r, "").strip()
        if (name and "Me emër" not in want) or (not name and "Pa emër" not in want):
            return False
        if not _in(r, lo, hi):
            return False
        return not t or t in name.casefold() or t == str(r + 1)

    pool = [r for r in persons if keep(r)]
    if view == ui.VIEW_DB:
        pos = {r: i for i, r in enumerate(persons)}
        pool.sort(key=lambda r: (not ss.names.get(r, "").strip(), pos[r]))
    st.caption(f"Po shfaqen **{len(pool):,}** nga {len(persons):,} persona".replace(",", " "))

# ----- përmbajtja e skedës -----
if view == ui.VIEW_SUG:
    ui.naming_view(persons, queue)
    ui.prewarm([x[0] for x in queue[:30]])
elif view == ui.VIEW_GRID:
    ui.people_bulk_bar()  # kur ka karta të zgjedhura: "Ky është...", "Bashkoji pa emër", "Fshihi"
    ui.person_grid(pool)
    ui.prewarm(pool[:63])
elif view == ui.VIEW_DB:
    ui.people_bulk_bar()
    ui.person_db(pool)
elif view == ui.VIEW_NOPHOTO and dbp is not None:
    dbp.nophoto_tab(q)

err = ss.pop("save_err", None)
if err:
    st.error(err, icon=":material/error:")

hid = sorted(ss.get("hidden") or set(), key=lambda r: -len(ui.person_paths(r))) if persons else []
if hid and view in (ui.VIEW_SUG, ui.VIEW_GRID):
    with st.expander(f":material/visibility_off: Të fshehur · {len(hid)} persona që s'i njeh ose s'të duhen"):
        st.caption("Nuk dalin te lista dhe nuk marrin dosje (fotot e tyre shkojnë te 'Të tjerë'). Mbahen mend edhe në "
                   "skanimet e tjera. **Ktheje** nëse e fshehe gabimisht.")
        thumbs = {r: (ai.face_thumb(*c, size=120, square=True) if (c := ui.cover(r)) else None) for r in hid[:42]}
        for i in range(0, min(len(hid), 42), 7):
            cols = st.columns(7, gap="small")
            for col, r in zip(cols, hid[i:i + 7]):
                with col.container(border=True, gap="small"):
                    if thumbs.get(r):
                        st.image(thumbs[r], width="stretch")
                    st.caption(f"{len(ui.person_paths(r))} foto")
                    st.button("Ktheje", icon=":material/visibility:", key=ui.gk(f"unhide_{r}"), on_click=ui._unhide,
                              args=(r,), width="stretch")
        if len(hid) > 42:
            st.caption(f"... dhe {len(hid) - 42} të tjerë.")

if view in (ui.VIEW_GRID, ui.VIEW_DB):
    known = ai.load_people()
    with st.expander(f":material/bookmark: Emrat që njeh programi · {len(known)}"):
        st.caption("Emrat ruhen vetëm në këtë kompjuter dhe njihen në çdo skanim tjetër. Këtu janë edhe emrat që nuk "
                   "dalin në këtë projekt.")
        st.markdown(" · ".join(f"**{n}** :gray[{len(vs)}]" for n, vs in sorted(known.items(), key=lambda x: x[0].casefold())))
        k1, k2, k3 = st.columns([2, 2, 1], vertical_alignment="bottom")
        fn = k1.selectbox("Harro një emër", sorted(known, key=str.casefold), index=None, key="forget_pick",
                          placeholder="Zgjidh emrin...")
        sure = k2.checkbox(f"Po, harroje {fn}" if fn else "Po, harroje", key="forget_sure", disabled=not fn)
        if k3.button("Harroje", icon=":material/delete:", key="forget_go", disabled=not (fn and sure), width="stretch"):
            ai.forget_name(fn)
            ss.pop("forget_pick", None)
            ss.pop("forget_sure", None)
            st.rerun()

if persons:
    ui.next_step("Vazhdo: Rendit", "rendit")
