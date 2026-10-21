"""Memory figures must retain their units and distinguish heap from metaspace and caches."""

from dmw_check_ab.container_memory import heap_used_bytes, parse_snapshot


def test_cgroup_totals_are_not_mistaken_for_process_rss() -> None:
    result = parse_snapshot("""current 104857600
peak 209715200
limit 3221225472
anon 83886080
file 15728640
kernel 5242880
pid1 java
VmRSS: 51200 kB
VmHWM: 76800 kB
""")
    assert result["current_bytes"] == 100 * 1024 * 1024
    assert result["peak_bytes"] == 200 * 1024 * 1024
    assert result["VmHWM_bytes"] == 75 * 1024 * 1024
    assert result["file_bytes"] == 15 * 1024 * 1024


def test_serial_heap_sums_generations_and_ignores_subspaces_and_metaspace() -> None:
    output = """1:
 def new generation total 491520K, used 123456K [0x1]
   eden space 100000K, 90% used [0x1]
 tenured generation total 1048576K, used 23456K [0x2]
 Metaspace used 65432K, committed 66000K, reserved 1000000K
  class space used 8192K, committed 9000K, reserved 100000K
"""
    assert heap_used_bytes(output) == (123456 + 23456) * 1024


def test_g1_heap_is_counted_once_and_unavailable_is_not_zero() -> None:
    assert heap_used_bytes("garbage-first heap total 524288K, used 12345K [0x1]") == 12345 * 1024
    assert heap_used_bytes("jcmd unavailable") is None
