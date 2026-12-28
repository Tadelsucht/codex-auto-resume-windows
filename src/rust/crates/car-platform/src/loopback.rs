//! Does Windows name these two live processes at opposite ends of one established
//! loopback connection? Never open a socket, read traffic or retain the table.
use std::collections::BTreeSet;
use windows::Win32::Foundation::ERROR_INSUFFICIENT_BUFFER;
use windows::Win32::NetworkManagement::IpHelper::{
    GetExtendedTcpTable, MIB_TCP_STATE_ESTAB, TCP_TABLE_OWNER_PID_CONNECTIONS,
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
                    TCP_TABLE_OWNER_PID_CONNECTIONS,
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
    let mut ends = BTreeSet::new();
    for row in rows.chunks_exact(width).take(count as usize) {
        let pid = row[width - 1];
        if (pid != app && pid != writer)
            || row[if v6 { 12 } else { 0 }] != MIB_TCP_STATE_ESTAB.0 as u32
        {
            continue;
        }
        let (a, b) = if v6 {
            (&row[..6], &row[6..12])
        } else {
            (&row[1..3], &row[3..5])
        };
        if a == b || !local(&a[..a.len() - 1]) || !local(&b[..b.len() - 1]) {
            continue;
        }
        let key = if pid == app { (a, b) } else { (b, a) };
        if ends.contains(&(pid != app, key)) {
            return true;
        }
        ends.insert((pid == app, key));
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_both_owners_of_the_same_established_local_connection() {
        let ip = u32::from_ne_bytes([127, 0, 0, 1]);
        let table = [2, 5, ip, 40, ip, 50, 10, 5, ip, 50, ip, 40, 20];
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
            2, 0, 0, 0, ip, 0, 40, 0, 0, 0, ip, 0, 50, 5, 10, 0, 0, 0, ip, 0, 50, 0, 0, 0, ip, 0,
            40, 5, 20,
        ];
        assert!(pairs(&v6, true, 10, 20));
        v6[19] = 1;
        assert!(!pairs(&v6, true, 10, 20));
    }
}
