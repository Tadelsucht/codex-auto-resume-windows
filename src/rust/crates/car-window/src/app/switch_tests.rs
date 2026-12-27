//! Pages join the window as a whole. Exercise both orders of the first reply and the first press.
use super::super::{Action, Scene, Surface};
use super::{ready, with_settings_scene};
use crate::{
    data::{Data, Read, tests::golden},
    drawn::Drawn,
    hero::Hero,
};
use car_platform::ui::window::{Event, Held, Pointer, Press};
use car_ui::{access::Chosen, chrome::Spoken, controls::tab::Tab, tree::Widget};

fn selected(s: &Scene, page: &str) {
    assert!(s.shell.names.contains(&page));
    for (&name, &id) in s.shell.names.iter().zip(&s.shell.tabs) {
        let tab = s.shell.tree.get::<Spoken<Tab>>(id).unwrap();
        assert_eq!(tab.0.is_chosen(), name == page);
        assert_eq!(
            tab.said().chosen,
            Some(if name == page {
                Chosen::Yes
            } else {
                Chosen::No
            })
        );
    }
}

fn switch(surface: &mut Surface<'_>, s: &mut Scene, d: &mut Data, page: &'static str) {
    let i = s.shell.names.iter().position(|&name| name == page).unwrap();
    let at = s.shell.tree.rect(s.shell.tabs[i]).centre();
    let press = Press::Left;
    assert_eq!(
        s.input(
            Event::Pointer(Pointer::Down {
                at,
                press,
                twice: false,
                held: Held::default()
            }),
            &d.page
        ),
        None
    );
    assert_eq!(
        s.input(Event::Pointer(Pointer::Up { at, press }), &d.page),
        Some(Action::Page(page))
    );
    let old = s.shell.page;
    d.show(page, 1);
    surface.rebuild(s, d, Hero::read("en", d, d.now));
    surface.contents(s, d);
    assert!(!s.shell.tree.holds(old));
    selected(s, page);
}

fn fields(s: &Scene) -> Vec<String> {
    s.shell
        .nodes
        .named
        .iter()
        .map(|&(key, id)| {
            let tree = &s.shell.tree;
            let mut item = format!("{key} {:?}", tree.pixels(id));
            tree.walk(|node| {
                if node.id == id
                    && let Some(w) = node.widget
                {
                    item.push_str(&format!(" {:?}", w.said().value));
                }
            });
            item
        })
        .collect()
}

#[test]
fn settings_opens_whole_on_either_side_of_the_reply_and_never_takes_back_a_later_press() {
    let mut direct = vec![];
    with_settings_scene(|surface, s, d| {
        ready(surface, s, d);
        direct = fields(s);
        assert!(direct.len() > 20, "{direct:?}");
        assert!(s.shell.footer.is_some());
    });
    for early in [false, true] {
        with_settings_scene(|surface, s, d| {
            switch(surface, s, d, "overview");
            if early {
                switch(surface, s, d, "settings");
            }
            ready(surface, s, d);
            if !early {
                switch(surface, s, d, "settings");
            }
            assert!(s.shell.footer.is_some());
            assert_eq!(fields(s), direct);
        });
    }
    with_settings_scene(|surface, s, d| {
        switch(surface, s, d, "overview");
        switch(surface, s, d, "settings");
        switch(surface, s, d, "history");
        ready(surface, s, d);
        selected(s, "history");
        assert!(s.shell.footer.is_none());
    });
}

#[test]
fn the_first_visit_has_the_room_and_the_pixels_of_a_return_visit() {
    with_settings_scene(|surface, s, d| {
        ready(surface, s, d);
        d.complete(Read::Dashboard, golden("dashboard"), 0);
        d.complete(Read::Statistics, golden("statistics"), 0);
        switch(surface, s, d, "overview");
        for page in [
            "diagnostics",
            "history",
            "pending",
            "settings",
            "statistics",
        ] {
            let mut visit = || {
                switch(surface, s, d, page);
                let at = s.shell.tree.pixels(s.shell.page);
                assert!(at.w > 600 && at.h > 200, "{page} {at:?}");
                let image = Drawn::of(
                    &mut s.shell.tree,
                    &surface.skin,
                    &surface.setter,
                    &s.clock,
                    surface.room,
                );
                switch(surface, s, d, "overview");
                image
            };
            let first = visit();
            assert!(first.changed(&visit()).is_empty(), "{page}");
        }
    });
}

#[test]
fn a_refresh_off_page_only_fills_the_list_when_shown_with_the_new_names_in_order() {
    use car_machine::json;
    use car_surface::wire::Reply;
    use car_ui::list::List;
    let rows = |count, name: &str| {
        (0..count).map(|i|format!(
        r#"{{"interruption_id":"r{i}","name":"{name} {i}","detected_at":{},"state":"waiting_backoff","code":"scheduled"}}"#,1800000000-i
    )).collect::<Vec<_>>().join(",")
    };
    let snapshot = |name: &str| {
        let text = format!(
            r#"{{"ok":true,"status":{{"version":"test"}},"pending":[{}],"history":[{}],"week":{{}}}}"#,
            rows(60, name),
            rows(200, name)
        );
        Ok(Reply::read(json::from_str(&text).unwrap()).unwrap())
    };
    with_settings_scene(|surface, s, d| {
        switch(surface, s, d, "overview");
        for (tick, name) in [(2, "Original"), (3, "Renamed")] {
            d.complete(Read::Dashboard, snapshot(name), tick);
            surface.contents(s, d);
            s.shell
                .tree
                .walk(|node| assert!(s.shell.tree.get::<List>(node.id).is_none()));
            for (page, count) in [("history", 200), ("pending", 60)] {
                switch(surface, s, d, page);
                let tree = &s.shell.tree;
                let mut seen = 0;
                tree.walk(|node| {
                    if let Some(list) = tree.get::<List>(node.id) {
                        seen += 1;
                        assert_eq!(list.rows().len(), count, "{page}");
                        assert_eq!(list.selected().unwrap().key, "r0");
                        for (i, row) in list.rows().iter().enumerate() {
                            assert_eq!(row.key, format!("r{i}"), "{page}");
                            assert!(
                                row.cells.iter().any(|c| c.contains(&format!("{name} {i}"))),
                                "{page} {:?}",
                                row.cells
                            );
                        }
                    }
                });
                assert_eq!(seen, 1);
                switch(surface, s, d, "overview");
            }
        }
    });
}
