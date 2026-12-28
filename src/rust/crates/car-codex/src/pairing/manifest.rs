//! Resolve a Store application's executable once per inventory. The process
//! family alone also names every helper and the package's bundled engines.
use super::*;
use crate::system::PackageRecord;
use car_platform::paths::normcase;
use std::io::Read;
use std::sync::Arc;

const MAX_BYTES: u64 = 1024 * 1024;

fn relative(path: &str) -> bool {
    path.len() <= 32767
        && path.to_ascii_lowercase().ends_with(".exe")
        && !path.contains([':', '/', '\0'])
        && path
            .split('\\')
            .all(|part| !part.is_empty() && !part.ends_with(['.', ' ']))
}

/// Use the resolved package folder, including a Store move to another
/// drive. Neither a manifest nor an image may redirect outside that folder.
pub(super) fn entry(system: &dyn System, root: &str) -> Option<String> {
    let file = winpath::join(root, "AppxManifest.xml");
    if normcase(&system.resolve(&file)?) != normcase(&file) {
        return None;
    }
    let mut xml = String::new();
    std::fs::File::open(file)
        .ok()?
        .take(MAX_BYTES + 1)
        .read_to_string(&mut xml)
        .ok()?;
    if xml.len() > MAX_BYTES as usize {
        return None;
    }
    let path =
        car_platform::appxstatus::application_executable(xml.trim_start_matches('\u{feff}'))?;
    if !relative(&path) {
        return None;
    }
    let image = winpath::join(root, &path);
    let resolved = system.resolve(&image)?;
    (inside(&resolved, root) && normcase(&resolved) == normcase(&image)).then_some(resolved)
}

struct Package {
    root: String,
    image: Option<String>,
}

fn installed(system: &dyn System, record: PackageRecord) -> Option<Package> {
    if !record.from_store || record.name != CODEX_APP_NAME || record.root.is_empty() {
        return None;
    }
    let root = system.resolve(&record.root)?;
    let name = points(&crate::paths::name_of(&root));
    let at = refold::literal(&name, 0, "OpenAI.Codex_")?;
    if !ends_with_publisher(&name[at..]) {
        return None;
    }
    let image = entry(system, &root);
    Some(Package { root, image })
}

struct Lookup {
    at: f64,
    reported: bool,
    packages: Vec<Package>,
}

static CACHE: Mutex<Option<Arc<Lookup>>> = Mutex::new(None);

pub(super) fn forget() {
    *CACHE.lock().unwrap_or_else(|p| p.into_inner()) = None;
}

fn lookup(system: &dyn System) -> Arc<Lookup> {
    let now = system.monotonic();
    let mut cache = CACHE.lock().unwrap_or_else(|p| p.into_inner());
    if let Some(held) = cache.as_ref()
        && (0.0..=INVENTORY_SECONDS).contains(&(now - held.at))
    {
        return Arc::clone(held);
    }
    let records = system.package_records(&codex_app_family());
    let reported = records.is_ok();
    let records = records.unwrap_or_default();
    let packages = if records.len() <= MAINS_KEPT {
        records
            .into_iter()
            .filter_map(|record| installed(system, record))
            .collect()
    } else {
        Vec::new()
    };
    let answer = Arc::new(Lookup {
        at: now,
        reported,
        packages,
    });
    *cache = Some(Arc::clone(&answer));
    answer
}

/// Without package information retain only the pre-existing path rules.
/// A reported installation never vouches for another folder beside it.
pub(super) fn main(system: &dyn System, path: &str) -> Option<bool> {
    let known = lookup(system);
    if !known.reported {
        return None;
    }
    Some(known.packages.iter().any(|pkg| {
        inside(path, &pkg.root)
            && match &pkg.image {
                Some(image) => normcase(path) == normcase(image),
                None => package_app(system, path),
            }
    }))
}

pub(super) fn named_main(system: &dyn System, path: &str) -> bool {
    main_slot(system, path) || (package_file(system, path) && main(system, path) == Some(true))
}

/// The registered application, or the historical places when the
/// inventory predates package information.
pub fn main_place(system: &dyn System, path: &str) -> bool {
    if !package_file(system, path) {
        return false;
    }
    main(system, path).unwrap_or_else(|| {
        main_slot(system, path)
            || package_parts(system, &points(path))
                .is_some_and(|(_, rest)| components(rest).is_some_and(|parts| parts.len() == 1))
    })
}
