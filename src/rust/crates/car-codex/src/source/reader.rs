//! One lazy binding per watched home. A weak reference lets the watcher
//! replace its backend, including an in-place change during a home rebuild.
use super::*;
use crate::compat::{files::stamp, probes::verdicts, standing::PASS};
use crate::documented::{self, Reader, Scope, Tables};
use crate::transport::Backend;
use std::sync::Weak;

struct Binding {
    backend: Weak<Mutex<Backend>>,
    current: Mutex<Option<(Image, Reader)>>,
}

#[derive(PartialEq)]
struct Image {
    home: String,
    exe: String,
    version: String,
    stamp: (u64, u64),
}

pub fn watch_reader(backend: &Arc<Mutex<Backend>>) -> Arc<dyn Tables> {
    Arc::new(Binding {
        backend: Arc::downgrade(backend),
        current: Mutex::default(),
    })
}

impl Tables for Binding {
    fn tables(&self, kind: &'static Kind, scope: &Scope) -> Result<Connection> {
        let index = match kind.name {
            "history" => 0,
            "queue" => 1,
            _ => return Err(Error::unavailable()),
        };
        if !documented::on() {
            return Err(Error::unavailable());
        }
        let mut held = self.current.lock().map_err(|_| Error::unavailable())?;
        {
            let backend = self.backend.upgrade().ok_or_else(Error::unavailable)?;
            let mut backend = backend.try_lock().map_err(|_| Error::unavailable())?;
            let image = Image {
                home: backend.codex_home.clone(),
                exe: backend.codex_exe.clone(),
                version: backend.product_version.clone(),
                stamp: stamp(&backend.codex_exe)?.ok_or_else(Error::unavailable)?,
            };
            if held.as_ref().is_some_and(|(old, _)| *old != image) {
                *held = None;
            }
            // Additional homes may have inherited the default engine without
            // having checked it on their own transport yet.
            if backend.last_checks().is_none() {
                backend.compatible().map_err(|_| Error::unavailable())?;
            }
            if verdicts(&backend).is_none_or(|answers| answers[index] != PASS) {
                return Err(Error::unavailable());
            }
            held.get_or_insert_with(|| {
                let reader = Reader::new(
                    backend.system.clone(),
                    &image.home,
                    &image.exe,
                    &image.version,
                );
                (image, reader)
            });
        }
        let (image, reader) = held.as_ref().ok_or_else(Error::unavailable)?;
        let db = reader.tables(kind, scope)?;
        if stamp(&image.exe)? != Some(image.stamp) {
            return Err(Error::unavailable());
        }
        Ok(db)
    }
}
