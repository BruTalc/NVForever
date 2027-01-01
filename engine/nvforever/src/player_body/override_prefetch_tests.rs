use super::*;

#[test]
fn only_the_latest_complete_override_set_reaches_the_rig() {
    let previous = Arc::new(HashMap::from([("idle.kf".into(), vec!["previous/idle.kf".into()])]));
    let stale = Arc::new(HashMap::from([("idle.kf".into(), vec!["stale/idle.kf".into()])]));
    let newest = Arc::new(HashMap::from([("idle.kf".into(), vec!["new/idle.kf".into()])]));
    let mut view = PlayerOverrides {
        paths: vec!["stale/idle.kf".into()],
        active: previous.clone(),
        pending: Some(stale),
        asked: None,
    };
    view.activate_ready(|_| false);
    assert!(Arc::ptr_eq(&view.active, &previous));

    view.paths = vec!["new/idle.kf".into(), "new/walk.kf".into()];
    view.pending = Some(newest.clone());
    view.activate_ready(|path| path.ends_with("idle.kf"));
    assert!(Arc::ptr_eq(&view.active, &previous));
    view.activate_ready(|_| true);
    assert!(Arc::ptr_eq(&view.active, &newest));
    assert!(view.pending.is_none());
}

#[test]
fn files_are_read_ahead_a_few_a_frame_and_after_the_set_in_use() {
    let mut ahead: std::collections::VecDeque<String> = (0..AHEAD_PER_FRAME + 3).map(|i| format!("{i}.kf")).collect();
    assert!(ahead_this_frame(&mut ahead, true).is_empty());
    assert_eq!(ahead.len(), AHEAD_PER_FRAME + 3);
    let first = ahead_this_frame(&mut ahead, false);
    assert_eq!((first.len(), first[0].as_str()), (AHEAD_PER_FRAME, "0.kf"));
    assert_eq!(ahead_this_frame(&mut ahead, false).len(), 3);
    assert!(ahead_this_frame(&mut ahead, false).is_empty());
}
