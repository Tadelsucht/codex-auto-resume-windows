//! A terminal engine can be a client of the desktop app's own tools.
//! Require the writer to listen and the app to connect. Match both ends and
//! the listener in one bounded snapshot per family, without opening sockets.
use std::collections::BTreeSet;
use windows::Win32::Foundation::ERROR_INSUFFICIENT_BUFFER;
use windows::Win32::NetworkManagement::IpHelper::{
    GetExtendedTcpTable, MIB_TCP_STATE_ESTAB, MIB_TCP_STATE_LISTEN, TCP_TABLE_OWNER_PID_ALL,
};
use windows::Win32::Networking::WinSock::{AF_INET, AF_INET6};

pub fn connected(app: u32, writer: u32) -> bool {
    if app == writer || app == 0 || writer == 0 || crate::realworld::stand_in_processes().is_some()
    {
        return false;
    }
    [AF_INET, AF_INET6].into_iter().any(|family| {
        let mut bytes = 0;
        let read = |buffer, size: &mut u32| {
            // SAFETY: first query supplies no buffer, second supplies at least *size bytes
            // aligned for the DWORD fields of both Windows OWNER_PID tables.
            unsafe {
                GetExtendedTcpTable(
                    buffer,
                    size,
                    false,
                    u32::from(family.0),
                    TCP_TABLE_OWNER_PID_ALL,
                    0,
                )
            }
        };
        if read(None, &mut bytes) != ERROR_INSUFFICIENT_BUFFER.0
            || !(4..=1024 * 1024).contains(&bytes)
        {
            return false;
        }
        let mut table = vec![0u32; (bytes as usize).div_ceil(4)];
        read(Some(table.as_mut_ptr().cast()), &mut bytes) == 0
            && pairs(&table, family == AF_INET6, app, writer)
    })
}

// MIB_TCP[6]TABLE_OWNER_PID starts with a DWORD count. Each IPv4 row is
// state, local address/port, remote address/port, PID. IPv6 places state
// just before PID and each address includes the interface scope DWORD.
fn pairs(table: &[u32], v6: bool, app: u32, writer: u32) -> bool {
    let width = if v6 { 14 } else { 6 };
    let Some((&count, rows)) = table.split_first() else {
        return false;
    };
    if count as usize > rows.len() / width {
        return false;
    }
    let local = |address: &[u32]| {
        if v6 {
            address == [0, 0, 0, 1u32.to_be(), 0]
        } else {
            address[0].to_ne_bytes()[0] == 127
        }
    };
    let entries = rows.chunks_exact(width).take(count as usize).map(|row| {
        let (a, b, state) = if v6 {
            ((&row[..5], row[5]), (&row[6..11], row[11]), row[12])
        } else {
            ((&row[1..2], row[2]), (&row[3..4], row[4]), row[0])
        };
        (state, row[width - 1], (a.0, a.1 as u16), (b.0, b.1 as u16))
    });
    let listeners: BTreeSet<_> = entries
        .clone()
        .filter(|&(state, _, _, _)| state == MIB_TCP_STATE_LISTEN.0 as u32)
        .map(|(_, pid, endpoint, _)| (endpoint, pid == writer))
        .collect();
    let any = &[0u32; 5][..if v6 { 5 } else { 1 }];
    let listens = |(addr, port), owner| {
        listeners.contains(&((addr, port), owner)) || listeners.contains(&((any, port), owner))
    };
    let mut ends = BTreeSet::new();
    for (state, pid, a, b) in entries {
        if state != MIB_TCP_STATE_ESTAB.0 as u32
            || (pid != app && pid != writer)
            || a == b
            || !local(a.0)
            || !local(b.0)
        {
            continue;
        }
        let (client, server) = if pid == app { (a, b) } else { (b, a) };
        if ends.contains(&(pid != app, client, server))
            && listens(server, true)
            && !listens(server, false)
            && !listens(client, false)
            && !listens(client, true)
        {
            return true;
        }
        ends.insert((pid == app, client, server));
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn the_writer_must_listen_at_the_connected_endpoint() {
        let ip = u32::from_ne_bytes([127, 0, 0, 1]);
        let other = u32::from_ne_bytes([127, 0, 0, 2]);
        let mut table = vec![3, 5, ip, 40, ip, 50, 10, 5, ip, 50, ip, 40, 20];
        for (addr, port, pid, expected) in [
            (ip, 40, 10, false), // terminal client connected to the app
            (ip, 51, 20, false),
            (ip, 50, 21, false),
            (other, 50, 20, false),
            (ip, 50, 20, true),
            (0, 50, 20, true),
        ] {
            table.truncate(13);
            table.extend([2, addr, port, 0, 0, pid]);
            assert_eq!(
                pairs(&table, false, 10, 20),
                expected,
                "{addr} {port} {pid}"
            );
        }
        table[0] = 4;
        table.extend([2, ip, 40, 0, 0, 10]);
        assert!(!pairs(&table, false, 10, 20), "both ends listen");
        table[0] = 2;
        assert!(!pairs(&table, false, 10, 20), "no listener in the snapshot");
    }

    #[test]
    fn only_both_owners_of_the_same_established_local_connection() {
        let ip = u32::from_ne_bytes([127, 0, 0, 1]);
        let table = [
            3, 5, ip, 40, ip, 50, 10, 5, ip, 50, ip, 40, 20, 2, ip, 50, 0, 0, 20,
        ];
        assert!(pairs(&table, false, 10, 20));
        assert!(!pairs(&table[..12], false, 10, 20));
        for (index, value) in [(1, 2), (6, 20), (12, 21), (9, 51), (11, 41)] {
            let mut wrong = table;
            wrong[index] = value;
            assert!(!pairs(&wrong, false, 10, 20));
        }
        let mut remote = table;
        remote[2] = 1;
        remote[10] = 1;
        assert!(!pairs(&remote, false, 10, 20));
        let ip = 1u32.to_be();
        let mut v6 = [
            3, 0, 0, 0, ip, 0, 40, 0, 0, 0, ip, 0, 50, 5, 10, 0, 0, 0, ip, 0, 50, 0, 0, 0, ip, 0,
            40, 5, 20, 0, 0, 0, ip, 0, 50, 0, 0, 0, 0, 0, 0, 2, 20,
        ];
        assert!(pairs(&v6, true, 10, 20));
        assert!(!pairs(&v6, true, 20, 10));
        v6[32] = 0;
        assert!(pairs(&v6, true, 10, 20));
        v6[34] = 51;
        assert!(!pairs(&v6, true, 10, 20));
        v6[34] = 50;
        v6[19] = 1;
        assert!(!pairs(&v6, true, 10, 20));
    }
}
