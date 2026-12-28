use super::*;

#[test]
fn schedule_card_also_reads_recent_once_and_caps_the_picker() {
    let mut f = feature("prompt_queue", "advanced-prompts", "{}");
    let shared = crate::lists::Shared::default();
    f.shared = Some(shared.clone());
    let d = Data::default();
    for visit in [true, false] {
        if visit {
            send(&mut f, &d, Message::Shown);
        } else {
            f.refresh(&mut vec![]);
        }
        let list = f.c.list.clone();
        send(
            &mut f,
            &d,
            Message::Reply(
                "advanced-list",
                Ok(Reply::Ok(fields([("result", list.into())]))),
            ),
        );
        send(
            &mut f,
            &d,
            ok(
                "advanced-statement",
                r#"{"done":true,"capability":"prompt_queue"}"#,
            ),
        );
        send(&mut f, &d, ok("advanced-watch-log", "{}"));
        let reads = calls(send(&mut f, &d, ok("advanced-prompts", r#"{"done":true}"#)));
        if visit {
            assert_eq!(reads, [("advanced-conversations".into(), "{}".into())]);
            send(
                &mut f,
                &d,
                ok(
                    "advanced-conversations",
                    r#"{"done":true,"conversations":[{"thread_id":"a","name":"A"}]}"#,
                ),
            );
            assert_eq!(
                shared.borrow().schedule_choices(),
                [("a".into(), "A".into())]
            );
        } else {
            assert!(reads.is_empty());
        }
    }
    let mut s = shared.borrow_mut();
    s.recent = (0..200).map(|i| (i.to_string(), i.to_string())).collect();
    s.names.push(("older".into(), "Older".into()));
    assert_eq!(s.schedule_choices(), s.recent);
}

#[test]
fn schedule_reads_recent_conversations_once_per_visit() {
    let mut bar = crate::schedule::Bar::new(true);
    bar.shared.replace(ready());
    let mut d = Data::default();
    let read = || [("advanced-conversations".to_string(), "{}".to_string())];
    assert_eq!(calls(send(&mut bar, &d, Message::Shown)), read());
    let reply = r#"{"done":true,"conversations":[{"thread_id":"new","name":"New"},{"thread_id":"old","name":"Old"}]}"#;
    send(&mut bar, &d, ok("advanced-conversations", reply));
    d.snapshot_revision += 1;
    assert!(calls(send(&mut bar, &d, Message::Tick)).is_empty());
    send(&mut bar, &d, Message::Press("schedule.add"));
    let draft = bar.shared.borrow().composing.borrow().upgrade().unwrap();
    assert_eq!(
        draft.borrow().names,
        [("new".into(), "New".into()), ("old".into(), "Old".into())]
    );
    assert!(
        bar.shared.borrow().names.is_empty(),
        "other pickers stay unchanged"
    );
    assert_eq!(calls(send(&mut bar, &d, Message::Shown)), read());
    send(
        &mut bar,
        &d,
        ok(
            "advanced-conversations",
            r#"{"done":true,"conversations":[]}"#,
        ),
    );
    assert!(bar.shared.borrow().recent.is_empty());
}
