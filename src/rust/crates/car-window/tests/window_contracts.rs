//! Window contracts that can be checked before a native handle exists.
use car_platform::ui::{
    Pixels,
    dpi::Dpi,
    frame::{Edges, Sizes},
    text::face_of,
};
use car_ui::{chrome::header, layout::Flow};

#[test]
fn display_keeps_the_remaining_fraction_until_the_floor() {
    for (used, left) in [
        (0., 100),
        (0.4, 100),
        (37.5, 63),
        (62.7, 38),
        (99.6, 1),
        (100., 0),
        (130., 0),
        (-5., 100),
        (f64::NAN, 100),
    ] {
        assert_eq!(car_window::display::usage_left(used), left);
    }
}

#[test]
fn every_catalog_uses_its_windows_script_face() {
    for &language in car_words::l10n::LOCALES {
        let expected = match language {
            "ko" => "Malgun Gothic",
            "ja" => "Yu Gothic UI",
            "zh-CN" => "Microsoft YaHei UI",
            "zh-TW" => "Microsoft JhengHei UI",
            "th" => "Leelawadee UI",
            _ => "Segoe UI",
        };
        assert_eq!(face_of(language), expected, "{language}");
    }
}

#[test]
fn a_dialog_keeps_the_client_size_asked_for_before_creation() {
    for dots in [96, 120, 144, 168, 192] {
        let dpi = Dpi::new(dots);
        let side = dpi.pixels(8.);
        let frame = Edges {
            left: side,
            right: side,
            bottom: side,
            top: 0,
        };
        let mut sizes = Sizes::new((600., 400.), (200., 100.));
        for (width, height) in [(600, 400), (624, 429)] {
            sizes.sized((width, height), dpi);
            assert_eq!(sizes.client(dpi), (width, height));
            assert_eq!(sizes.window(dpi, frame), (width + 2 * side, height + side));
        }
    }
}

#[test]
fn caption_is_in_the_end_corner_clear_of_the_headline() {
    for dots in [96, 120, 144, 168, 192] {
        let dpi = Dpi::new(dots);
        let px = |n| dpi.pixels(n);
        let card = Pixels::new(px(13.), px(27.), px(800.), px(76.));
        for lang in ["en", "ar", "he", "fa"] {
            let h = header(card, dpi, Flow::of(lang), [px(20.), px(16.)]);
            let c = h.caption;
            let close = c.close.unwrap().at;
            let min = c.minimise.unwrap().at;
            let max = c.maximise.unwrap().at;
            let step = if lang == "en" { 1 } else { -1 };
            assert_eq!(close.x - max.x, step * (px(34.) + px(4.)));
            assert_eq!(max.x - min.x, close.x - max.x);
            for button in [close, min, max] {
                assert_eq!((button.w, button.h), (px(34.), px(26.)));
                assert_eq!(button.y - card.y, px(10.));
            }
            let (inset, clear) = if lang == "en" {
                (
                    card.x + card.w - close.x - close.w,
                    min.x - h.headline.x - h.headline.w,
                )
            } else {
                (close.x - card.x, h.headline.x - min.x - min.w)
            };
            assert_eq!(inset, px(10.));
            assert_eq!(clear, px(8.));
        }
    }
}
