use super::super::Action;
use super::*;
use crate::{
    data::{Read, tests::golden},
    drawn::Drawn,
};
use car_platform::ui::frame::Bounds;
use car_platform::ui::window::{Event, Held, Pointer, Press};
use car_ui::list::List;

/// LED1. A switch paints the list on the first pass, including a switch
/// before the Dashboard reply. No second timer or pointer event is sent.
#[test]
fn the_first_frame_after_each_tab_press_has_a_whole_list() {
    for appearance in [Appearance::Light, Appearance::Dark] {
        with_settings_scene(|surface, s, d| {
            let drawing = Drawing::new().unwrap();
            surface.skin = Skin::new(&drawing, Theme::new(appearance, Design::Soft, None));
            d.show("overview", 0);
            surface.rebuild(s, d, Hero::read("en", d, d.now));
            surface.contents(s, d);
            for (step, (index, page)) in [
                (2, "history"),
                (1, "pending"),
                (2, "history"),
                (1, "pending"),
            ]
            .into_iter()
            .enumerate()
            {
                if step == 1 {
                    d.complete(Read::Dashboard, golden("dashboard"), 1);
                }
                let at = s.shell.tree.rect(s.shell.tabs[index]).centre();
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
                d.show(page, step as u64 + 2);
                surface.rebuild(s, d, Hero::read("en", d, d.now));
                surface.contents(s, d);
                let tree = &mut s.shell.tree;
                let first = Drawn::of(tree, &surface.skin, &surface.setter, &s.clock, surface.room);
                let mut lists = 0;
                let mut rows = 0;
                tree.walk(|node| {
                    let Some(list) = tree.get::<List>(node.id) else {
                        return;
                    };
                    let at = tree.pixels(node.id);
                    if at.w <= 0 || at.h <= 0 {
                        return;
                    }
                    lists += 1;
                    if step == 0 {
                        assert!(list.rows().is_empty())
                    }
                    rows += list.rows().len();
                    let top = at.y + (list.header * surface.room.scale).round() as i32;
                    assert!(top > at.y && top < at.bottom());
                    let mut black = 0;
                    for y in top..at.bottom() {
                        for x in at.x..at.right() {
                            if first.at(x, y) == [0; 3] {
                                black += 1;
                            }
                        }
                    }
                    assert!(
                        black * 20 < at.w * (at.bottom() - top),
                        "{page} {step}: {black} black pixels in {at:?}"
                    );
                });
                assert!(lists > 0, "no list on {page} at {step}");
                if step > 0 {
                    assert!(rows > 0, "no rows on {page} at {step}")
                }
                let settled =
                    Drawn::of(tree, &surface.skin, &surface.setter, &s.clock, surface.room);
                assert!(
                    first.changed(&settled).is_empty(),
                    "{page} {step} changed on a second paint"
                );
            }
        });
    }
}
