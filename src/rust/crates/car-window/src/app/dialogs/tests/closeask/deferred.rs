use super::*;

#[test]
fn disarm_then_close_then_edit() {
    for edited in [false, true] {
        for ok in [false, true] {
            let mut p = Pump::draft("settings");
            p.press("undo");
            p.press("disarm");
            p.close();
            assert!(p.book.stopping() && !p.book.close && !p.host.drawing());
            if edited {
                p.press("edit");
            }
            let Read::Page(id) = p.data.drain().pop().unwrap().0 else { panic!() };
            let answer = if ok {
                Ok(car_surface::wire::Reply::Ok(Default::default()))
            } else {
                Err(crate::bridge::Error::Lost)
            };
            p.book.reply(id, answer, &mut p.data);
            p.turn();
            assert_eq!(p.book.closes(), ok && !edited);
            assert_eq!(p.host.drawing(), ok && edited);
        }
    }
}
