//! One host stock per merchant, even with Shared Loot off (#6396).
use super::*;
use nvf_coop::vendor::{self as wire, Body, Line, Vendor};
use nvf_play::menu::{model::{vendor, MenuModel}, ActiveMenu};
use nvf_play::{repair::RepairServices, script::ScriptState, sim::SimState};

struct Watch {
    merchant: u32,
    id: u32,
    sent: Option<(i32, Vec<Line>)>,
}

#[derive(Default)]
pub(super) struct State {
    pub inbox: Vec<(u8, Vendor)>,
    watching: BTreeMap<u8, Watch>,
    // A stream restart may repeat the last order. Keep its answer for this run.
    pub(super) answered: BTreeMap<u8, Vendor>,
    sweep: f32,
    open: Option<(u32, u32)>,
    stock: Vec<Line>,
    sent: Option<(u32, f32)>,
}

impl State {
    pub fn restart(&mut self, id: u8) {
        self.watching.remove(&id);
        self.inbox.retain(|(from, _)| *from != id);
        if id == 0 {
            self.open = None;
            self.stock.clear();
            self.sent = None;
        }
    }

    pub fn left(&mut self, id: u8) {
        self.restart(id);
        self.answered.remove(&id);
    }
}

fn send(link: &Link, to: Option<u8>, v: &Vendor) -> bool {
    link.send_reliable(to, wire::pack(v))
}

#[allow(clippy::too_many_arguments)]
pub(super) fn tick(
    mut coop: ResMut<Coop>,
    sim: Option<ResMut<SimState>>,
    script: Option<ResMut<ScriptState>>,
    active: Option<ResMut<ActiveMenu>>,
    repair: Option<ResMut<RepairServices>>,
    tweaks: Option<Res<nvf_play::tweaks::TweakSettings>>,
    mut changed: MessageWriter<nvf_play::RefChanged>,
    time: Res<Time>,
) {
    let coop = &mut *coop;
    let (Some(link), Some(mut sim), Some(mut script), Some(mut active), Some(mut repair)) =
        (coop.link.as_ref(), sim, script, active, repair) else { return };
    let st = &mut coop.repl.vendors;
    let now = time.elapsed_secs();
    if !link.is_host() {
        if st.inbox.is_empty() && st.open == active.0.as_ref().and_then(MenuModel::vendor_watch)
            && active.0.as_ref().and_then(MenuModel::vendor_request).is_none() && repair.vendor_request().is_none() {
            return;
        }
        guest(link, st, &mut sim, &mut script, &mut active, &mut repair, now);
        return;
    }
    if st.inbox.is_empty() && (st.watching.is_empty() || now < st.sweep) { return; }
    let near = |id: u8, merchant: u32, sim: &SimState, script: &ScriptState| {
        let Some((_, p)) = coop.peers.get(&id).filter(|p| !p.lost).and_then(|p| p.samples.back()) else { return false };
        let g = checks::Guest { space: space_of(p.place), feet: p.feet };
        let r = FormId(merchant);
        checks::vendor(&checks::SimWorld { sim, combat: None, phys: None }, &g, merchant)
            && script.rt.as_ref().is_some_and(|rt| !rt.game.is_dead(r) && !rt.game.starts_dead(r))
    };
    for (id, v) in std::mem::take(&mut st.inbox) {
        let merchant = v.merchant;
        match &v.body {
            Body::Close => {
                if st.watching.get(&id).is_some_and(|w| (w.merchant, w.id) == (merchant, v.id)) {
                    st.watching.remove(&id);
                }
                continue;
            }
            Body::Open => {
                st.watching.insert(id, Watch { merchant, id: v.id, sent: None });
                continue;
            }
            Body::Trade { .. } | Body::Repair { .. } => {}
            _ => continue,
        }
        if let Some(prev) = st.answered.get(&id) {
            if prev.id == v.id {
                send(link, Some(id), prev);
                continue;
            }
            if v.id < prev.id { continue; }
        }
        let mut body = Body::Refused;
        if near(id, merchant, &sim, &script) {
            match &v.body {
                Body::Trade { .. } if st.watching.get(&id).is_some_and(|w| w.merchant == merchant && w.sent.is_some()) => {
                    if let Some((goods, loose)) = vendor::host_trade(&mut script, &mut sim, &v, tweaks.as_deref()) {
                        for r in loose {
                            changed.write(nvf_play::RefChanged { bought: true, ..nvf_play::RefChanged::new(r.0) });
                        }
                        body = Body::Granted(goods);
                    }
                }
                Body::Repair { .. } if nvf_play::repair::host_repair(&mut script, &mut sim, &v).is_some() => {
                    body = Body::Granted(Vec::new());
                }
                _ => {}
            }
        }
        if matches!(body, Body::Granted(_)) && active.0.as_ref().is_some_and(|m| m.trade.is_some() && !m.coop) {
            // Also covers a different merchant sharing this container. Leave an
            // unrelated basket alone when its rows and payment are still available.
            if let Some(m) = active.0.as_mut() {
                let basket = |m: &MenuModel| m.trade.as_ref().map(|t| (t.offered.clone(), t.paid()));
                let before = basket(m);
                vendor::refresh(m, &mut sim, &mut script);
                if before != basket(m) {
                    m.invalidate_vendor_offer();
                    vendor::refresh(m, &mut sim, &mut script);
                }
            }
        }
        let answer = Vendor { body, ..v };
        send(link, Some(id), &answer);
        st.answered.insert(id, answer);
    }

    // Also catch trades by the host's own player, script changes and restocks.
    st.sweep = now + 0.25;
    st.watching.retain(|&id, w| {
        let (merchant, order) = (w.merchant, w.id);
        let tell = |body| send(link, Some(id), &Vendor { merchant, id: order, body });
        let stock = near(id, merchant, &sim, &script)
            .then(|| vendor::host_menu(&mut script, &mut sim, FormId(merchant))).flatten().map(|m| m.vendor_stock());
        let Some(stock) = stock else {
            tell(Body::Refused);
            return false;
        };
        if w.sent.as_ref() != Some(&stock) {
            let (caps, rows) = &stock;
            let mut chunks = rows.chunks(wire::LINES).peekable();
            loop {
                let lines = chunks.next().unwrap_or_default().to_vec();
                let last = chunks.peek().is_none();
                if !tell(Body::Stock { caps: *caps, last, lines }) { return false; }
                if last { break; }
            }
            w.sent = Some(stock);
        }
        true
    });
}

fn guest(link: &Link, st: &mut State, sim: &mut SimState, script: &mut ScriptState, active: &mut ActiveMenu, repair: &mut RepairServices, now: f32) {
    let watch = active.0.as_ref().and_then(MenuModel::vendor_watch);
    if st.open != watch {
        st.stock.clear();
        if let Some((merchant, id)) = st.open.take() {
            send(link, None, &Vendor { merchant, id, body: Body::Close });
        }
        if let Some((merchant, id)) = watch {
            if send(link, None, &Vendor { merchant, id, body: Body::Open }) { st.open = watch; }
        }
    }
    for (_, v) in std::mem::take(&mut st.inbox) {
        if Some((v.merchant, v.id)) == watch {
            let Some(m) = active.0.as_mut() else { continue };
            match v.body {
                Body::Stock { caps, last, lines } => {
                    st.stock.extend(lines);
                    if !last { continue; }
                    m.show_vendor(caps, &st.stock);
                    st.stock.clear();
                }
                Body::Refused => {
                    m.show_vendor(0, &[]);
                    m.status = Some("Vendor unavailable".into());
                }
                _ => continue,
            }
            vendor::refresh(m, sim, script);
        } else if matches!(v.body, Body::Granted(_) | Body::Refused) {
            repair.vendor_answer(script, sim, &v);
            if let Some(m) = active.0.as_mut() {
                if let Some(a) = m.vendor_answer(&mut sim.world, &v) {
                    if let Some(rt) = script.rt.as_mut() {
                        if a.traded > 0 {
                            rt.game.count_stat(fnv_game::misc_stats::BARTER_AMOUNT_TRADED, f64::from(a.traded));
                        }
                        if !a.sold.is_empty() {
                            nvf_play::script::with_world(rt, sim, |rt| rt.game.sold(&a.sold));
                        }
                    }
                    vendor::refresh(m, sim, script);
                }
            }
        }
    }
    let request = active.0.as_ref().and_then(MenuModel::vendor_request).or_else(|| repair.vendor_request());
    if let Some(v) = request {
        // A malformed or local-only form would be dropped by the guard without
        // reaching the host's request handler. Do not lock the menu waiting for it.
        let forms = HostForms { forms: sim.forms, refs: sim.refs };
        if let Body::Trade { lines, .. } | Body::Repair { lines, .. } = &v.body {
            if lines.iter().any(|l| !forms.item(l.base) || !forms.item_data(l.base, &l.data)) {
                st.inbox.push((0, Vendor { merchant: v.merchant, id: v.id, body: Body::Refused }));
                return;
            }
        }
        if st.sent.is_none_or(|(id, retry)| v.id != id || now >= retry) && send(link, None, v) {
            st.sent = Some((v.id, now + 2.0));
        }
    } else {
        st.sent = None;
    }
}
