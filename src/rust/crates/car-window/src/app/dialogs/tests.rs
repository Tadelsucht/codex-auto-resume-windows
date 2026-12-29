//! A question over a dialog, with real windows that are never shown (`own.rs` leaves `show` out of a test).
use super::*;
use crate::{
    page::{Effect, Page},
    pages::PageSpec,
};
use car_platform::ui::window::Key as Stroke;
use car_ui::{
    controls::button::Weight,
    dialog::{Answer as Buttons, Dialog, Prompt},
    edit::{Editor, Field, Kind as Edit, TextField},
    layout::Style,
};

thread_local! {
    static TOLD: RefCell<Vec<(Key, Outcome)>> = const { RefCell::new(vec![]) };
    /// The words of the lower dialog as its page read them last.
    static READ: RefCell<String> = const { RefCell::new(String::new()) };
    /// The keys its page was given, and [`WHEEL`] for a turn of that.
    static HEARD: RefCell<Vec<u16>> = const { RefCell::new(vec![]) };
}
const SPEC: crate::pages::PageSpec = PageSpec {
    name: "asker",
    tab: "",
    create: || Box::new(Asker),
};
const WHEEL: u16 = 0;
mod answers;
struct Asker;
impl Page for Asker {
    fn build(&mut self, _: &mut crate::page::View<'_>) {}
    fn receive(&mut self, m: Message, _: &Data, out: &mut Vec<Effect>) {
        match m {
            Message::Press("low") => out.push(Effect::Ask("low", question(true))),
            Message::Press("looked at") => {
                let Ask::Dialog(make) = question(true) else {
                    return;
                };
                out.push(Effect::Ask(
                    "looked at",
                    Ask::Dialog(Box::new(move |setter, m, room, skin| {
                        let mut d = make(setter, m, room, skin)?;
                        d.manner.answers = car_ui::dialog::Answers::Open;
                        Ok(d)
                    })),
                ))
            }
            Message::Press("high") => out.push(Effect::Over("high", question(false))),
            Message::Answered(key, ResultOf::Dialog(outcome, _)) => {
                TOLD.with_borrow_mut(|told| told.push((key, outcome)))
            }
            _ => {}
        }
    }
    fn dialog(&mut self, key: Key, s: &Session, e: Option<&Event>, _: &Data, _: &mut Vec<Effect>) {
        if key == "low" {
            let heard = match e {
                Some(Event::Key(k)) => Some(k.code),
                Some(Event::Pointer(Pointer::Wheel { .. })) => Some(WHEEL),
                _ => None,
            };
            HEARD.with_borrow_mut(|all| all.extend(heard));
            s.with_dialog(|d| {
                d.tree.walk(|n| {
                    if let Some(e) = d.tree.get::<Editor>(n.id) {
                        READ.set(e.value().to_owned())
                    }
                })
            });
        }
    }
}
fn question(typed: bool) -> Ask {
    Ask::Dialog(Box::new(move |setter, m, room, skin| {
        let mut d = Dialog::build(
            Prompt {
                title: "Example",
                close: "Close",
                body: "Example",
                answer: Buttons::Question {
                    accept: "Yes",
                    cancel: "No",
                    weight: Weight::Primary,
                    start_on_cancel: false,
                },
            },
            setter,
            m,
            room.flow,
            skin,
        )?;
        if typed {
            let mut words = Editor::new(Field::new(Edit::Line, "Words"));
            words.load("as typed");
            let id = d.tree.add(d.card, Style::default(), Some(Box::new(words)));
            let room = d.room;
            d.arrange(setter, m, room, "Example")?;
            d.focus(&Clock::new(Motion::Nothing), id.unwrap(), By::Keyboard);
        }
        Ok(d)
    }))
}

struct Bench {
    host: Host,
    owner: Rc<Window>,
    _mail: Rc<RefCell<Mail>>,
    drawing: Drawing,
    data: Data,
}
impl Bench {
    fn own(&self, at: usize) -> &Own {
        let Kind::Own(own) = &self.host.live[at].kind else {
            panic!()
        };
        own
    }
    fn press(&self, at: usize, code: u16) {
        self.own(at)
            .mail
            .borrow_mut()
            .0
            .push_back(Event::Key(Stroke {
                code,
                down: true,
                again: false,
                held: Default::default(),
            }))
    }
    fn step(&mut self, surface: &mut Surface<'_>, s: &mut Scene) {
        surface.book.flush(&mut self.data, 0);
        self.host.review(&mut surface.book, false);
        self.host
            .step(
                &self.owner,
                surface,
                s,
                &self.data,
                &self.drawing,
                Pixels::new(-3000, 0, 3000, 1500),
            )
            .unwrap();
    }
}

/// A window with a page that asks, and no dialog yet.
fn asking(run: impl FnOnce(&mut Bench, &mut Surface<'_>, &mut Scene)) {
    let _aware = PerMonitor::enter();
    let mail = Rc::new(RefCell::new(Mail::default()));
    let theme = measure::preferences().theme;
    let plan = Plan {
        kind: ui::window::Kind::Main,
        title: TITLE,
        at: Pixels::new(-2400, 100, 1000, 618),
        sizes: Sizes::new((1000., 618.), (800., 420.)),
        framed: Some(chrome::framed(&theme)),
    };
    let drawing = Drawing::new().unwrap();
    let mut surface = Surface {
        book: Book::default(),
        locale: "en",
        plug: &crate::plug::NoPlug,
        skin: Skin::new(&drawing, theme),
        egg_day: None,
        setter: Typesetter::new(&drawing, "en", Reading::LeftToRight),
        room: Room {
            width: 1000,
            height: 618,
            scale: 1.,
            flow: Flow::LeftToRight,
        },
        commands: Default::default(),
    };
    let mut bench = Bench {
        host: Host::default(),
        owner: Rc::new(Window::unshown(plan, &mail).unwrap()),
        _mail: mail,
        drawing,
        data: Data::default(),
    };
    let clock = Rc::new(Clock::new(Motion::Nothing));
    let hero = Hero::read("en", &bench.data, 0.);
    let shell = surface.build(&bench.data, &clock, &hero);
    let mut s = Scene {
        providers: Default::default(),
        shell,
        clock,
        hero,
        router: Router::default(),
    };
    surface.book.page(SPEC);
    run(&mut bench, &mut surface, &mut s)
}
fn send(b: &Bench, surface: &mut Surface<'_>, key: Key) {
    surface.book.deliver("asker", Message::Press(key), &b.data)
}

/// The dialog stands on a denser screen than the window's, which is laid out and drawn between two turns of it.
#[test]
#[ignore = "gui_lock.sh, a hidden window and its dialogs, never shown"]
fn a_dialog_on_a_denser_screen_is_drawn_at_its_own_scale_in_every_turn() {
    asking(|bench, surface, s| {
        send(bench, surface, "low");
        bench.step(surface, s);
        let dpi = Dpi::new(288);
        let scale = dpi.scale() / bench.owner.dpi().scale();
        assert_ne!(scale, 1.);
        let scaled = Event::Scaled(dpi);
        bench.own(0).mail.borrow_mut().0.push_back(scaled);
        for turn in 0..3 {
            bench.step(surface, s);
            let own = bench.own(0);
            assert_eq!(own.session.with_dialog(|d| d.room.scale), Some(scale));
            assert_eq!(own.setter.scale(), scale, "{turn}");
            assert_eq!(surface.setter.scale(), 1., "{turn}");
            surface.contents(s, &bench.data);
        }
    })
}

#[test]
#[ignore = "gui_lock.sh, a hidden window and its dialogs, never shown"]
fn a_question_over_a_dialog_is_answered_alone_and_the_one_under_it_stays() {
    asking(|bench, surface, s| {
        let told = || TOLD.take();
        send(bench, surface, "low");
        bench.step(surface, s);
        assert_eq!(bench.host.live.len(), 1);
        let words = |b: &Bench| {
            b.own(0)
                .session
                .with_dialog(|d| {
                    let id = d.focus.unwrap();
                    d.tree.get::<Editor>(id).unwrap().value().to_owned()
                })
                .unwrap()
        };
        let enabled =
            |b: &Bench, at: usize| b.own(at).session.with_window(Window::enabled).unwrap();
        for (key, outcome) in [(27, Outcome::Cancel), (13, Outcome::Accept)] {
            send(bench, surface, "high");
            bench.step(surface, s);
            assert_eq!(bench.host.live.len(), 2, "the one under it stays open");
            assert!(!enabled(bench, 0) && enabled(bench, 1) && !bench.owner.enabled());
            // Whatever still reaches the one below is not for it.
            bench.press(0, 27);
            bench.press(0, 13);
            bench.press(0, 65);
            bench.step(surface, s);
            assert_eq!(bench.host.live.len(), 2);
            assert_eq!(told(), []);
            assert!(HEARD.take().is_empty());
            bench.press(1, key);
            bench.step(surface, s);
            assert_eq!(told(), [("high", outcome)]);
            assert_eq!(bench.host.live.len(), 1);
            assert!(enabled(bench, 0) && !bench.owner.enabled());
            assert_eq!(words(bench), "as typed");
        }
        // A syllable is still being composed as Enter answers: the page has read it by then.
        let field = bench.own(0).session.with_dialog(|d| {
            let id = d.focus.unwrap();
            d.tree.get::<Editor>(id).unwrap().ime_target()
        });
        let Some(ui::ime::Target::Field(inbox)) = field else {
            panic!()
        };
        inbox.post(ui::ime::Message::Change(ui::ime::Update {
            preedit: Some("한".into()),
            ..Default::default()
        }));
        bench.step(surface, s);
        assert_eq!(READ.take(), "as typed");
        bench.press(0, 13);
        bench.step(surface, s);
        assert_eq!(told(), [("low", Outcome::Accept)]);
        assert!(READ.take().contains('한'));
        send(bench, surface, "low");
        bench.step(surface, s);
        // The one below ends, and what is over it with it: that one is told first.
        send(bench, surface, "high");
        bench.step(surface, s);
        let below = bench.own(0).session.clone();
        use ui::window::modal::{Observer, Signal};
        below.notify(false, Signal::Shutdown);
        bench.step(surface, s);
        assert_eq!(
            told(),
            [("high", Outcome::Cancel), ("low", Outcome::Cancel)]
        );
        assert!(!bench.host.active() && bench.owner.enabled());
        // Its page never says what it makes of the yes: it can be written in and left all the same.
        for close in [false, true] {
            send(bench, surface, "looked at");
            bench.step(surface, s);
            bench.press(0, 13);
            bench.step(surface, s);
            assert!(bench.own(0).session.checking());
            assert_eq!(told(), []);
            bench.own(0).mail.borrow_mut().0.push_back(Event::Text('!'));
            bench.step(surface, s);
            if close {
                let session = bench.own(0).session.clone();
                session.notify(false, Signal::Close);
            } else {
                bench.press(0, 27);
            }
            bench.step(surface, s);
            assert_eq!(told(), [("looked at", Outcome::Cancel)]);
        }
        assert!(!bench.owner.visible());
    })
}

#[test]
#[ignore = "gui_lock.sh, a hidden window, never shown"]
fn a_window_under_a_prompt_of_windows_is_left_on_and_takes_no_input() {
    let _aware = PerMonitor::enter();
    let mail = Rc::new(RefCell::new(Mail::default()));
    let plan = Plan {
        kind: ui::window::Kind::Main,
        title: TITLE,
        at: Pixels::new(-2400, 100, 1000, 618),
        sizes: Sizes::new((1000., 618.), (800., 420.)),
        framed: Some(chrome::framed(&measure::preferences().theme)),
    };
    let owner = Window::unshown(plan, &mail).unwrap();
    assert!(owner.free());
    let (hold, number) = lent(&owner);
    assert_eq!(number, owner.number());
    assert!(owner.enabled(), "the prompt switches it off, and on again");
    assert!(owner.held() && !owner.free());
    drop(hold);
    assert!(owner.free() && !owner.visible());
}

/// The dialog turns a box itself. A page that was told as well turned it a second time (review 1227).
#[test]
#[ignore = "gui_lock.sh, a hidden window and its dialogs, never shown"]
fn a_turn_of_the_wheel_over_a_box_is_not_the_pages_too() {
    asking(|bench, surface, s| {
        send(bench, surface, "low");
        bench.step(surface, s);
        let (over, beside) = bench
            .own(0)
            .session
            .with_dialog(|d| {
                let mut boxed = None;
                d.tree.walk(|n| {
                    if d.tree.get::<Editor>(n.id).is_some() {
                        boxed = Some(n.id)
                    }
                });
                let rect = d.tree.rect(boxed.unwrap());
                (rect.centre(), ui::Point::new(rect.x, rect.y - 4.))
            })
            .unwrap();
        let text = bench.own(0).text;
        for (at, heard) in [(over, vec![]), (beside, vec![WHEEL])] {
            HEARD.with_borrow_mut(Vec::clear);
            let at = ui::Point::new(at.x * text, at.y * text);
            let turned = Event::Pointer(Pointer::Wheel {
                at,
                notches: -1.,
                across: false,
                held: Default::default(),
            });
            bench.own(0).mail.borrow_mut().0.push_back(turned);
            bench.step(surface, s);
            assert_eq!(HEARD.with_borrow(Clone::clone), heard, "{at:?}");
        }
    })
}

mod closeask {
    use super::*;
    mod deferred;
    struct Draft(bool);
    impl Page for Draft {
        fn build(&mut self, _: &mut crate::page::View<'_>) {}
        fn dirty(&self) -> bool {
            self.0
        }
        fn receive(&mut self, m: Message, _: &Data, out: &mut Vec<Effect>) {
            match m {
                Message::Press("undo") => self.0 = false,
                Message::Press("edit") => self.0 = true,
                Message::Press("disarm") => out.push(Effect::Call(
                    "power-disarm",
                    crate::bridge::Call::read("power-disarm"),
                    crate::page::Work::Action,
                )),
                Message::Press("write") => out.push(Effect::Call(
                    "save",
                    crate::bridge::Call::read("conversation-message"),
                    crate::page::Work::Beside,
                )),
                Message::Press("save") => out.push(Effect::Call(
                    "save",
                    crate::bridge::Call::read("enabled"),
                    crate::page::Work::Action,
                )),
                Message::Reply("save", Ok(_)) => self.0 = false,
                _ => {}
            }
        }
    }
    #[derive(Default)]
    struct Pump {
        host: Host,
        book: Book,
        data: Data,
    }
    impl Pump {
        fn draft(name: Key) -> Self {
            let mut p = Self::default();
            p.book.page(PageSpec {
                name,
                tab: "",
                create: || Box::new(Draft(true)),
            });
            p
        }
        fn close(&mut self) {
            let stop = self
                .host
                .exit(&Event::Close, &mut self.book, &self.data, false);
            assert!(!stop);
            self.turn();
        }
        fn turn(&mut self) {
            self.book.flush(&mut self.data, 0);
            self.host.review(&mut self.book, false);
        }
        fn press(&mut self, k: Key) {
            self.book.deliver("settings", Message::Press(k), &self.data);
            self.turn();
        }
    }
    #[test]
    fn settings_without_bridge() {
        let mut p = Pump::draft("settings");
        p.close();
        assert!(!p.book.closes());
    }
    #[test]
    fn tools_save_waits() {
        for reverted in [false, true] {
            let mut p = Pump::draft("tools");
            p.book.deliver("tools", Message::Press("write"), &p.data);
            if reverted {
                p.book.deliver("tools", Message::Press("undo"), &p.data);
            }
            p.close();
            assert_eq!(p.host.exit, Exit::Waiting);
            let Read::Page(id) = p.data.drain().pop().unwrap().0 else {
                panic!()
            };
            p.book.reply(
                id,
                Ok(car_surface::wire::Reply::Ok(Default::default())),
                &mut p.data,
            );
            p.turn();
            assert!(p.book.close);
            assert_eq!(p.host.exit, Exit::Idle);
        }
    }
    #[test]
    fn tools() {
        let mut p = Pump::draft("tools");
        p.close();
        assert!(!p.book.closes());
    }
    #[test]
    fn scheduled() {
        let mut p = Pump::draft("advanced");
        p.close();
        assert!(!p.book.closes());
    }
    #[test]
    fn repeated_close() {
        let mut p = Pump::draft("settings");
        p.close();
        p.close();
        assert!(!p.book.closes());
    }
    #[test]
    fn installer_takes_over() {
        let mut p = Pump::draft("settings");
        p.close();
        assert!(!p.book.closes());
        p.host.exit = Exit::Asking("settings");
        p.host.review(&mut p.book, true);
        assert_eq!(p.host.exit, Exit::Idle);
        assert!(!p.book.close && p.book.dirty());
    }
    #[test]
    fn composition_first() {
        assert!(super::super::super::editing::finishes(&Event::Close));
    }
    #[test]
    fn save_lost() {
        let mut p = Pump::draft("settings");
        p.press("save");
        p.close();
        assert!(p.book.saving());
        assert!(!p.book.close);
        let crate::data::Read::Page(id) = p.data.drain().pop().unwrap().0 else {
            panic!()
        };
        p.book
            .reply(id, Err(crate::bridge::Error::Lost), &mut p.data);
        p.turn();
        assert!(!p.book.closes());
        assert_eq!(p.host.exit, Exit::Ready);
    }
    #[test]
    fn dialog_failure() {
        let mut p = Pump::draft("settings");
        p.close();
        assert!(!p.book.closes());
        p.host.exit = Exit::Asking("settings");
        p.host.answered(ResultOf::Unavailable, &mut p.book, &p.data);
        assert!(!p.book.closes());
        p.close();
        assert!(p.book.close);
    }
    #[test]
    fn edited_after_save() {
        let mut p = Pump::draft("settings");
        p.press("save");
        p.close();
        p.book.page(PageSpec {
            name: "tools",
            tab: "",
            create: || Box::new(Draft(true)),
        });
        let Read::Page(id) = p.data.drain().pop().unwrap().0 else {
            panic!()
        };
        p.book.reply(
            id,
            Ok(car_surface::wire::Reply::Ok(Default::default())),
            &mut p.data,
        );
        p.turn();
        assert!(!p.book.closes());
        assert_eq!(p.host.exit, Exit::Ready);
    }
    #[test]
    #[ignore = "gui_lock.sh, unshown owner and dialogs"]
    fn closeask_keys() {
        asking(|b, v, s| {
            v.book.page(PageSpec {
                name: "settings",
                tab: "",
                create: || Box::new(Draft(true)),
            });
            for code in [27, 13, 0] {
                b.host.exit(&Event::Close, &mut v.book, &b.data, false);
                b.step(v, s);
                assert_eq!(b.host.live.len(), 1);
                if code == 0 {
                    let session = &b.own(0).session;
                    session.press(session.with_dialog(|d| d.close).unwrap())
                } else {
                    b.press(0, code)
                }
                b.step(v, s);
                assert!(!v.book.closes() && !b.host.active() && v.book.dirty());
            }
        });
    }
    #[test]
    #[ignore = "gui_lock.sh, unshown owner and dialogs"]
    fn closeask_owner_notification_keeps_the_editor() {
        use ui::window::modal::{Observer, Signal};
        asking(|b, v, s| {
            send(b, v, "low");
            b.step(v, s);
            let editor = b.own(0).session.clone();
            let focus = editor.with_dialog(|d| d.focus).flatten().unwrap();
            let Some(ui::ime::Target::Field(inbox)) =
                editor.with_dialog(|d| d.tree.get::<Editor>(focus).unwrap().ime_target())
            else {
                panic!()
            };
            inbox.post(ui::ime::Message::Change(ui::ime::Update {
                preedit: Some("Z".into()),
                ..Default::default()
            }));
            b.step(v, s);
            editor.notify(true, Signal::Close);
            b.step(v, s);
            assert!(
                b.host.active(),
                "the owner receives Close after this notification"
            );
            v.book.page(PageSpec {
                name: "tools",
                tab: "",
                create: || Box::new(Draft(true)),
            });
            b.host.exit(&Event::Close, &mut v.book, &b.data, false);
            b.step(v, s);
            assert_eq!(b.host.live.len(), 2);
            assert!(READ.take().contains('Z'));
            b.press(1, 27);
            b.step(v, s);
            assert_eq!(b.host.live.len(), 1);
            assert_eq!(editor.with_dialog(|d| d.focus), Some(Some(focus)));
            assert_eq!(
                editor
                    .with_dialog(|d| d.tree.get::<Editor>(focus).unwrap().value().to_owned())
                    .unwrap(),
                "Zas typed"
            );
        });
    }
    #[test]
    #[ignore = "gui_lock.sh, unshown owner and dialogs"]
    fn closeask_while_open() {
        for action in ["again", "install", "undo", "discard", "open"] {
            asking(|b, v, s| {
                v.book.page(PageSpec {
                    name: "settings",
                    tab: "",
                    create: || Box::new(Draft(true)),
                });
                b.host.exit(&Event::Close, &mut v.book, &b.data, false);
                b.step(v, s);
                b.step(v, s);
                assert_eq!(b.host.live.len(), 1);
                match action {
                    "again" => {
                        b.host.exit(&Event::Close, &mut v.book, &b.data, false);
                    }
                    "install" => b.host.review(&mut v.book, true),
                    "undo" => v.book.deliver("settings", Message::Press("undo"), &b.data),
                    "discard" => {
                        let q = &b.own(0).session;
                        q.press(q.with_dialog(|d| d.accept.unwrap()).unwrap())
                    }
                    _ => {
                        assert!(b.host.foreground_question(|_| {}));
                        assert_eq!(b.host.live.len(), 1);
                        b.press(0, 27);
                    }
                }
                b.step(v, s);
                b.step(v, s);
                assert!(!b.host.active(), "{action}");
                assert_eq!(
                    v.book.close,
                    matches!(action, "undo" | "discard"),
                    "{action}"
                );
                assert_eq!(v.book.dirty(), action != "undo");
                if matches!(action, "again" | "open") {
                    assert_eq!(b.data.page, "settings")
                }
            });
        }
    }
    #[test]
    fn own_setup() {
        let mut p = Pump::draft("settings");
        assert!(!p.host.exit(&Event::Close, &mut p.book, &p.data, true));
        p.turn();
        assert!(!p.book.close);
        assert_eq!(p.host.exit, Exit::Idle);
    }
    #[test]
    fn save_whole() {
        let mut p = Pump::draft("settings");
        p.press("save");
        p.close();
        assert_eq!(p.host.exit, Exit::Waiting);
        let Read::Page(id) = p.data.drain().pop().unwrap().0 else {
            panic!()
        };
        p.book.reply(
            id,
            Ok(car_surface::wire::Reply::Ok(Default::default())),
            &mut p.data,
        );
        p.turn();
        assert!(p.book.close);
        assert_eq!(p.host.exit, Exit::Idle);
    }
    #[test]
    fn session_end() {
        let mut p = Pump::draft("settings");
        assert!(p.host.exit(&Event::EndSession, &mut p.book, &p.data, false));
        assert_eq!(p.host.exit, Exit::Idle);
    }
    #[test]
    fn saved_page() {
        let mut p = Pump::draft("settings");
        p.press("undo");
        p.close();
        assert!(p.book.close);
        assert_eq!(p.host.exit, Exit::Idle);
    }
}
