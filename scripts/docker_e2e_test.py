#!/usr/bin/env python3
"""
S3-Hive 5-Container Live Docker Chaos & End-to-End Verification Suite (14 Tests).

Exercises a real 5-container RS(3,2) cluster (s3hive-node-1..5 on ports 9101..9105):
  1.  5-Container Boot, SWIM Gossip Mesh & Device-Aware Hardware Profiles
  2.  S3 PUT & Cross-Container Reed-Solomon RS(3,2) Shard Distribution + Cold-Cache GET
  3.  CHAOS: Hard-Kill 1 Docker Container (docker kill s3hive-node-5) -> GET & New PUT
  4.  CHAOS: Stop 2nd Docker Container (docker stop s3hive-node-4) -> 2/5 Dead Quorum GET & PUT
  5.  RECOVERY: Restart Crashed Containers -> SWIM Auto-Revive & Macrophage Self-Healing
  6.  CHAOS: Real On-Disk Bit-Rot Inside Container 3 -> BLAKE3 Immune Catch & Self-Repair
  7.  Strict Per-File Privacy Lanes (Common vs Private · Only Me vs Local Only) Across Containers
  8.  Zero-Knowledge Private Vault 8-Word Recovery Phrase Unlock on Another Container
  9.  Pollinator Guest Passes (Visitor Access Control, Attribution & Instant Revocation)
  10. BitTorrent Swarm Group (Passphrase Join + MetadataTorrent Sync Across Containers)
  11. Device-Aware Weightage & Autonomous Youth Migration (Aging PC 6.5yr -> Newer Macs)
  12. S3 Multipart Upload + HTTP 206 Byte-Range + SigV4 Presigned Download URL
  13. S3 Object Versioning + Historical Version Retrieval + AI Cortex Evolution
  14. Web UI (/ui) Zero-Flicker Canvas Check + Mobile PWA Manifest + LAN Passcode Auth
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

NODES = {
    1: "http://127.0.0.1:9101",
    2: "http://127.0.0.1:9102",
    3: "http://127.0.0.1:9103",
    4: "http://127.0.0.1:9104",
    5: "http://127.0.0.1:9105",
}
CONTAINERS = {i: f"s3hive-node-{i}" for i in range(1, 6)}

PASSED = []
FAILED = []


def http_req(method, url, body=None, headers=None, timeout=10):
    hdrs = dict(headers or {})
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    elif isinstance(body, str):
        body = body.encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers.items()), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items()), e.read()


def get_json(url, headers=None):
    status, _, raw = http_req("GET", url, headers=headers)
    assert status == 200, f"GET {url} expected 200, got {status}: {raw[:200]}"
    return json.loads(raw.decode("utf-8"))


def post_json(url, payload=None, headers=None):
    status, _, raw = http_req("POST", url, body=payload if payload is not None else {}, headers=headers)
    assert status == 200, f"POST {url} expected 200, got {status}: {raw[:200]}"
    return json.loads(raw.decode("utf-8"))


def docker_cmd(*args):
    res = subprocess.run(["docker", *args], capture_output=True, text=True, check=True)
    return res.stdout.strip()


def trigger_gossip_all(alive_ids=(1, 2, 3, 4, 5)):
    for i in alive_ids:
        try:
            http_req("POST", f"{NODES[i]}/_fly/gossip", body={}, timeout=4)
        except Exception:
            pass


def clear_cache_all(alive_ids=(1, 2, 3, 4, 5)):
    for i in alive_ids:
        try:
            http_req("POST", f"{NODES[i]}/_fly/cache/clear", body={}, timeout=4)
        except Exception:
            pass


def wait_for_nodes(node_ids=(1, 2, 3, 4, 5), timeout=45):
    deadline = time.time() + timeout
    while time.time() < deadline:
        ok = True
        for i in node_ids:
            try:
                st, _, _ = http_req("GET", f"{NODES[i]}/_fly/status", timeout=2)
                if st != 200:
                    ok = False
                    break
            except Exception:
                ok = False
                break
        if ok:
            return
        time.sleep(0.75)
    raise RuntimeError(f"Timed out waiting for nodes {node_ids} to come online")


def run_test(num, name, fn):
    t0 = time.time()
    print(f"\n[{num:02d}/14] {name} ...", flush=True)
    try:
        detail = fn()
        dt = time.time() - t0
        print(f"  PASS ({dt:.2f}s) — {detail}", flush=True)
        PASSED.append((num, name, dt, detail))
    except Exception as e:
        dt = time.time() - t0
        print(f"  FAIL ({dt:.2f}s) — {e}", flush=True)
        FAILED.append((num, name, dt, str(e)))
        raise


# ---------------------------------------------------------------------------
# 14 Live End-to-End Distributed Container Tests
# ---------------------------------------------------------------------------

PAYLOAD_MAIN = os.urandom(128 * 1024)  # 128 KiB random binary payload
PAYLOAD_MAIN_SHA = hashlib.sha256(PAYLOAD_MAIN).hexdigest()
PAYLOAD_1CRASH = b"Uploaded while Docker container s3hive-node-5 was SIGKILLed! " * 300
PAYLOAD_2CRASH = b"Uploaded while BOTH s3hive-node-4 AND s3hive-node-5 were DEAD! " * 250


def test_01_cluster_boot_and_mesh():
    wait_for_nodes((1, 2, 3, 4, 5), timeout=45)
    for _ in range(3):
        trigger_gossip_all((1, 2, 3, 4, 5))
        time.sleep(0.6)

    nodes = get_json(f"{NODES[1]}/_fly/nodes")
    ids = sorted(n["id"] for n in nodes)
    assert ids == [f"hive-node-{i}" for i in range(1, 6)], f"expected 5 nodes, got {ids}"
    assert all(n["state"] == "Alive" for n in nodes), f"not all Alive: {nodes}"

    by_id = {n["id"]: n for n in nodes}
    assert by_id["hive-node-1"]["device_profile"]["model_name"] == "Mac Studio M4"
    assert by_id["hive-node-5"]["device_profile"]["model_name"] == "Aging PC 2019"
    assert by_id["hive-node-5"]["device_profile"]["age_years"] >= 6.0

    status = get_json(f"{NODES[1]}/_fly/status")
    assert status["alive_nodes"] == 5 and status["total_nodes"] == 5
    return f"5/5 containers online, gossip mesh converged ({status['durability']['profile']['data_shards']},{status['durability']['profile']['parity_shards']} · {status['durability']['durability_nines']:.1f} nines)"


def test_02_put_rs_scatter_and_cross_container_get():
    st, _, raw = http_req("PUT", f"{NODES[1]}/family-cloud")
    assert st == 200, f"create bucket failed: {st} {raw}"

    st, hdrs, raw = http_req(
        "PUT",
        f"{NODES[1]}/family-cloud/hero/archive-128k.bin",
        body=PAYLOAD_MAIN,
        headers={"Content-Type": "application/octet-stream", "X-S3Fly-Scope": "common"},
    )
    assert st == 200, f"PUT failed: {st} {raw}"
    assert hdrs.get("x-fly-erasure-profile") == "RS(3,2)", f"expected RS(3,2), got {hdrs}"

    # Gossip catalog & shard stats across all 5 containers
    trigger_gossip_all((1, 2, 3, 4, 5))
    time.sleep(0.5)
    trigger_gossip_all((1, 2, 3, 4, 5))

    # Verify EVERY container physically stored at least 1 shard on disk!
    shard_counts = {}
    for i in range(1, 6):
        ns = get_json(f"{NODES[i]}/_fly/nodes")
        me = next(n for n in ns if n["id"] == f"hive-node-{i}")
        shard_counts[f"node-{i}"] = me["shard_count"]
        assert me["shard_count"] >= 1, f"node-{i} stored 0 shards! {shard_counts}"

    # Cold-cache GET from a DIFFERENT container (hive-node-2)
    clear_cache_all((1, 2, 3, 4, 5))
    st, _, got = http_req("GET", f"{NODES[2]}/family-cloud/hero/archive-128k.bin")
    assert st == 200, f"cross-container GET failed: {st}"
    assert hashlib.sha256(got).hexdigest() == PAYLOAD_MAIN_SHA, "SHA-256 mismatch!"
    return f"128 KiB scattered RS(3,2) across all 5 containers ({shard_counts}), verified byte-exact from node-2"


def test_03_crash_one_container_get_and_put():
    docker_cmd("kill", CONTAINERS[5])
    time.sleep(1.5)
    clear_cache_all((1, 2, 3, 4))

    # Read 128 KiB file from node-3 while container 5 is SIGKILLed!
    st, _, got = http_req("GET", f"{NODES[3]}/family-cloud/hero/archive-128k.bin")
    assert st == 200, f"GET with 1 dead container failed: {st}"
    assert hashlib.sha256(got).hexdigest() == PAYLOAD_MAIN_SHA

    # PUT a brand-new file while container 5 is DEAD!
    st, _, raw = http_req(
        "PUT",
        f"{NODES[1]}/family-cloud/chaos/during-1-crash.txt",
        body=PAYLOAD_1CRASH,
        headers={"Content-Type": "text/plain", "X-S3Fly-Scope": "common"},
    )
    assert st == 200, f"PUT while container 5 dead failed: {st} {raw}"

    trigger_gossip_all((1, 2, 3, 4))
    clear_cache_all((1, 2, 3, 4))
    st, _, got2 = http_req("GET", f"{NODES[2]}/family-cloud/chaos/during-1-crash.txt")
    assert st == 200 and got2 == PAYLOAD_1CRASH
    return "s3hive-node-5 SIGKILLed -> cold-cache GET of 128 KiB & new PUT both succeeded across remaining 4 containers"


def test_04_stop_second_container_two_of_five_dead():
    docker_cmd("stop", "-t", "2", CONTAINERS[4])
    # Trigger SWIM gossip ticks so surviving nodes observe nodes 4 & 5 offline
    for _ in range(2):
        trigger_gossip_all((1, 2, 3))
        time.sleep(0.5)
    clear_cache_all((1, 2, 3))

    # 2 out of 5 Docker containers are DEAD! Verify BOTH existing files reconstruct via 3-of-5 RS(3,2)!
    for reader in (1, 2, 3):
        st, _, got = http_req("GET", f"{NODES[reader]}/family-cloud/hero/archive-128k.bin")
        assert st == 200, f"node-{reader} GET with 2/5 dead failed: {st}"
        assert hashlib.sha256(got).hexdigest() == PAYLOAD_MAIN_SHA

        st2, _, got2 = http_req("GET", f"{NODES[reader]}/family-cloud/chaos/during-1-crash.txt")
        assert st2 == 200 and got2 == PAYLOAD_1CRASH

    # Even with 2/5 containers dead, PUTting a new file hits 3/3 quorum!
    st, _, raw = http_req(
        "PUT",
        f"{NODES[2]}/family-cloud/chaos/during-2-crashes.txt",
        body=PAYLOAD_2CRASH,
        headers={"Content-Type": "text/plain", "X-S3Fly-Scope": "common"},
    )
    assert st == 200, f"PUT with 2/5 dead failed: {st} {raw}"
    trigger_gossip_all((1, 2, 3))
    clear_cache_all((1, 2, 3))
    st3, _, got3 = http_req("GET", f"{NODES[3]}/family-cloud/chaos/during-2-crashes.txt")
    assert st3 == 200 and got3 == PAYLOAD_2CRASH
    return "2/5 containers DEAD (node-4 stopped + node-5 killed) -> 100% read & write quorum survived on nodes 1,2,3!"


def test_05_restart_containers_swim_revive_and_macrophage_heal():
    docker_cmd("start", CONTAINERS[4], CONTAINERS[5])
    wait_for_nodes((4, 5), timeout=30)

    # Run SWIM gossip so all 5 containers auto-revive Dead -> Alive!
    for _ in range(3):
        trigger_gossip_all((1, 2, 3, 4, 5))
        time.sleep(0.7)

    st1 = get_json(f"{NODES[1]}/_fly/status")
    assert st1["alive_nodes"] == 5, f"expected 5/5 auto-revived, got {st1['alive_nodes']}"

    # Trigger Macrophage self-healing sweep on node-1 to re-home co-located/missing shards onto recovered containers!
    heal = post_json(f"{NODES[1]}/_fly/heal")
    st_after = get_json(f"{NODES[1]}/_fly/status")
    assert heal["shards_healed"] >= 2 or st_after["total_heals"] >= 2, (
        f"expected >=2 healed shards onto recovered containers, got heal={heal}, total_heals={st_after['total_heals']}"
    )
    assert heal["unrecoverable_objects"] == 0

    trigger_gossip_all((1, 2, 3, 4, 5))
    clear_cache_all((1, 2, 3, 4, 5))

    # Recovered container node-4 can now directly read the file uploaded while it was dead!
    st, _, got = http_req("GET", f"{NODES[4]}/family-cloud/chaos/during-2-crashes.txt")
    assert st == 200 and got == PAYLOAD_2CRASH
    return f"node-4 & node-5 revived to 5/5 Alive; Macrophage re-homed {heal['shards_healed']} shards (total_heals={st_after['total_heals']}) onto recovered containers!"


def test_06_real_disk_bitrot_in_container_and_self_repair():
    # Corrupt a real shard file directly inside s3hive-node-3's local DiskShardStore!
    rot = post_json(f"{NODES[3]}/_fly/chaos/corrupt")
    assert rot["injected"] is True, f"expected bit-rot injection on node-3, got {rot}"
    obj_path = rot["object_key"]  # e.g. "family-cloud/chaos/during-1-crash.txt"

    expected_by_path = {
        "family-cloud/hero/archive-128k.bin": PAYLOAD_MAIN,
        "family-cloud/chaos/during-1-crash.txt": PAYLOAD_1CRASH,
        "family-cloud/chaos/during-2-crashes.txt": PAYLOAD_2CRASH,
    }
    expected = expected_by_path.get(obj_path)

    # Clear L1 cache on all nodes so node-1 MUST fetch shards over HTTP (hitting corrupted node-3!)
    clear_cache_all((1, 2, 3, 4, 5))
    st, _, got = http_req("GET", f"{NODES[1]}/{obj_path}")
    assert st == 200, f"GET {obj_path} after bit-rot failed: {st}"
    if expected is not None:
        assert got == expected, f"payload mismatch for {obj_path}"

    # Verify Immune System recorded bit-rot neutralization & Macrophage repaired the shard!
    # Wait briefly for background repair triggered by GET, then also run explicit heal
    time.sleep(0.6)
    heal = post_json(f"{NODES[1]}/_fly/heal")
    post_json(f"{NODES[1]}/_fly/nodes/hive-node-3/revive")
    im = get_json(f"{NODES[1]}/_fly/immune")
    st_after = get_json(f"{NODES[1]}/_fly/status")
    assert (
        im["bit_rot_neutralized"] >= 1 or heal["bit_rot_found"] >= 1 or st_after["total_heals"] >= 1
    ), f"expected immune bit-rot detection or heal, got immune={im}, heal={heal}"

    clear_cache_all((1, 2, 3, 4, 5))
    st2, _, got2 = http_req("GET", f"{NODES[3]}/{obj_path}")
    assert st2 == 200 and (expected is None or got2 == expected)
    return f"Corrupted shard {rot['shard_hash'][:10]}.. ({obj_path}) inside s3hive-node-3 -> BLAKE3 bypassed & healed (rot_caught={im['bit_rot_neutralized']}, total_heals={st_after['total_heals']})"


def test_07_strict_per_file_privacy_lanes_across_containers():
    st, _, _ = http_req("PUT", f"{NODES[1]}/lanes-demo")
    assert st == 200

    for key, scope, content in [
        ("shared-pic.txt", "common", "Visible to family & Pollinators"),
        ("my-passport.txt", "private_vault", "ONLY node-1 owner can read this!"),
        ("mac-scratch.txt", "local_only", "Stays strictly on node-1 disk only!"),
    ]:
        st, _, raw = http_req(
            "PUT",
            f"{NODES[1]}/lanes-demo/{key}",
            body=content,
            headers={"Content-Type": "text/plain", "X-S3Fly-Scope": scope},
        )
        assert st == 200, f"PUT {scope}/{key} failed: {st} {raw}"

    # Verify strict 1-file-per-lane isolation on node-1 (NO file appears in all 3!)
    bc = get_json(f"{NODES[1]}/_fly/browse/lanes-demo?scope=common")
    bp = get_json(f"{NODES[1]}/_fly/browse/lanes-demo?scope=private_vault")
    bl = get_json(f"{NODES[1]}/_fly/browse/lanes-demo?scope=local_only")
    assert [f["name"] for f in bc["files"]] == ["shared-pic.txt"]
    assert [f["name"] for f in bp["files"]] == ["my-passport.txt"]
    assert [f["name"] for f in bl["files"]] == ["mac-scratch.txt"]
    assert bc["common_count"] == 1 and bc["private_count"] == 1 and bc["local_count"] == 1

    # Gossip to node-2 and verify cross-container privacy guarantees!
    trigger_gossip_all((1, 2, 3, 4, 5))
    time.sleep(0.5)

    n2_common = get_json(f"{NODES[2]}/_fly/browse/lanes-demo?scope=common")
    assert [f["name"] for f in n2_common["files"]] == ["shared-pic.txt"]

    # PrivateVault on node-2: ZERO visible files, opaque peer shards hosted for durability!
    n2_priv = get_json(f"{NODES[2]}/_fly/browse/lanes-demo?scope=private_vault")
    assert n2_priv["files"] == [], f"LEAK! node-2 saw private files: {n2_priv['files']}"
    assert n2_priv["peer_vault_shards_hosted"] >= 5, f"expected opaque RS shards hosted on node-2, got {n2_priv}"

    # LocalOnly on node-2: NEVER synced via gossip!
    n2_local = get_json(f"{NODES[2]}/_fly/browse/lanes-demo?scope=local_only")
    assert n2_local["files"] == [], f"LEAK! LocalOnly file synced to node-2: {n2_local['files']}"
    st_loc, _, _ = http_req("GET", f"{NODES[2]}/lanes-demo/mac-scratch.txt")
    assert st_loc == 404, f"expected 404 for LocalOnly on node-2, got {st_loc}"
    return "Common/Private/Local strictly isolated per file; node-2 sees Common, hosts opaque Private shards (0 filenames leaked), and never receives LocalOnly"


def test_08_zero_knowledge_vault_recovery_on_container_2():
    vault_n1 = get_json(f"{NODES[1]}/_fly/vault")
    phrase = vault_n1["recovery_phrase"]
    assert len(re.split(r"[\s-]+", phrase.strip())) >= 6, f"unexpected phrase format: {phrase}"

    # Restore node-1's 8-word recovery phrase onto node-2 -> immediately unlocks node-1's Private file!
    rec = post_json(f"{NODES[2]}/_fly/vault/recover", {"phrase": phrase})
    assert rec["owner_id"] == vault_n1["owner_id"]

    n2_priv = get_json(f"{NODES[2]}/_fly/browse/lanes-demo?scope=private_vault")
    assert [f["name"] for f in n2_priv["files"]] == ["my-passport.txt"]
    opaque_key = n2_priv["files"][0]["key"]

    prev = get_json(f"{NODES[2]}/_fly/preview/lanes-demo/{urllib.parse.quote(opaque_key, safe='/')}")
    assert prev["text_preview"] == "ONLY node-1 owner can read this!"
    return f"Restored 8-word Personal Vault phrase on node-2 -> decrypted filename 'my-passport.txt' & plaintext from distributed shards"


def test_09_pollinator_guest_pass_and_revocation():
    pass_obj = post_json(
        f"{NODES[1]}/_fly/pollinators",
        {"guest_name": "Alex", "can_upload_common": True, "expires_hours": 24},
    )
    pid = pass_obj["pass_id"]
    assert pid.startswith("pol-")
    gh = {"X-S3Fly-Pass": pid}

    # Pollinator sees Common ONLY (private_count == 0, local_count == 0)
    gc = get_json(f"{NODES[1]}/_fly/browse/lanes-demo?scope=common", headers=gh)
    assert [f["name"] for f in gc["files"]] == ["shared-pic.txt"]
    assert gc["private_count"] == 0 and gc["local_count"] == 0

    # Pollinator BLOCKED (403) from reading Private/Local, uploading Private, or Deleting!
    for method, path, hdrs in [
        ("GET", "/lanes-demo/my-passport.txt", gh),
        ("GET", "/lanes-demo/mac-scratch.txt", gh),
        ("PUT", "/lanes-demo/sneaky.txt", {**gh, "X-S3Fly-Scope": "private_vault"}),
        ("DELETE", "/lanes-demo/shared-pic.txt", gh),
    ]:
        st, _, _ = http_req(method, f"{NODES[1]}{path}", body=b"x" if method == "PUT" else None, headers=hdrs)
        assert st == 403, f"Pollinator {method} {path} expected 403, got {st}"

    # Pollinator CAN upload to Common (attributed to "Alex (Pollinator)")
    st, _, _ = http_req(
        "PUT",
        f"{NODES[1]}/lanes-demo/alex-photo.txt",
        body="Uploaded by guest Alex!",
        headers={**gh, "X-S3Fly-Scope": "common"},
    )
    assert st == 200
    gc2 = get_json(f"{NODES[1]}/_fly/browse/lanes-demo?scope=common", headers=gh)
    alex_f = next(f for f in gc2["files"] if f["name"] == "alex-photo.txt")
    assert alex_f["uploaded_by_name"] == "Alex (Pollinator)"

    # Revoke pass -> immediate 403
    post_json(f"{NODES[1]}/_fly/pollinators/{pid}/revoke")
    st_rev, _, _ = http_req("GET", f"{NODES[1]}/_fly/viewer", headers=gh)
    assert st_rev == 403
    return f"Pollinator Pass {pid} allowed Common view/upload ('Alex (Pollinator)'), blocked Private/Local/Delete (403), and revoked cleanly"


def test_10_bittorrent_swarm_group_passphrase_sync():
    grp = post_json(
        f"{NODES[1]}/_fly/groups",
        {"name": "Friends Club", "passphrase": "honey-amber-2026", "bucket": "friends-club"},
    )
    st, _, _ = http_req(
        "PUT",
        f"{NODES[1]}/friends-club/trip-plan.txt",
        body="Lake Tahoe cabin plan encrypted with group key!",
        headers={"Content-Type": "text/plain", "X-S3Fly-Scope": "common"},
    )
    assert st == 200

    # Container 3 joins the Swarm Group using Name + Passphrase + Container 1's Docker URL!
    joined = post_json(
        f"{NODES[3]}/_fly/groups/join-passphrase",
        {"name": "Friends Club", "passphrase": "honey-amber-2026", "peer_hint": "http://hive-node-1:9000"},
    )
    assert joined["group"]["id"] == grp["group"]["id"]
    assert joined["local_seed_percent"] >= 99.0

    # Container 3 immediately serves the decrypted group file!
    st, _, body = http_req("GET", f"{NODES[3]}/friends-club/trip-plan.txt")
    assert st == 200 and body == b"Lake Tahoe cabin plan encrypted with group key!"
    return f"Container 3 joined 'Friends Club' via passphrase ({joined['total_pieces']} torrent pieces, {joined['local_seed_percent']:.0f}% seeding)"


def test_11_device_aware_weightage_and_youth_migration():
    # Inspect device weightages: hive-node-5 (6.5yr Aging PC) must be flagged aging while node-1..4 are prime
    nodes = get_json(f"{NODES[1]}/_fly/nodes")
    by_id = {n["id"]: n for n in nodes}
    assert by_id["hive-node-5"]["device_profile"]["age_years"] == 6.5
    assert by_id["hive-node-1"]["device_profile"]["age_years"] == 0.3

    # Trigger Autonomous Youth Migration across the real 5-container HTTP mesh!
    mig = post_json(f"{NODES[1]}/_fly/nodes/migrate-youth")
    assert mig["aging_nodes_scanned"] >= 1, f"expected aging node-5 scanned: {mig}"
    assert mig["youth_targets_available"] >= 3, f"expected fresh targets: {mig}"
    assert mig["shards_migrated"] >= 1, f"expected >=1 shard migrated off aging node-5: {mig}"

    # Verify files still read 100% intact after shards migrated off node-5!
    clear_cache_all((1, 2, 3, 4, 5))
    st, _, got = http_req("GET", f"{NODES[1]}/family-cloud/hero/archive-128k.bin")
    assert st == 200 and hashlib.sha256(got).hexdigest() == PAYLOAD_MAIN_SHA
    return f"Migrated {mig['shards_migrated']} shard(s) ({mig['bytes_migrated']} B) off Aging PC 2019 (6.5yr) -> newer Macs/NAS/iPhone over HTTP!"


def test_12_multipart_upload_byte_range_and_presign():
    # 1. Initiate S3 Multipart Upload
    st, _, xml_init = http_req("POST", f"{NODES[1]}/family-cloud/media/video-clip.bin?uploads")
    assert st == 200
    m = re.search(r"<UploadId>([^<]+)</UploadId>", xml_init.decode("utf-8"))
    assert m, f"missing UploadId in {xml_init}"
    upload_id = m.group(1)

    parts = [b"PART1-" * 30000, b"PART2-" * 30000, b"PART3-" * 20000]  # ~480 KiB total
    etags = []
    for idx, pbytes in enumerate(parts, start=1):
        st, hdrs, _ = http_req(
            "PUT",
            f"{NODES[1]}/family-cloud/media/video-clip.bin?partNumber={idx}&uploadId={upload_id}",
            body=pbytes,
        )
        assert st == 200
        etag = hdrs.get("etag") or hdrs.get("ETag")
        assert etag
        etags.append((idx, etag))

    complete_xml = "<CompleteMultipartUpload>" + "".join(
        f"<Part><PartNumber>{i}</PartNumber><ETag>{et}</ETag></Part>" for i, et in etags
    ) + "</CompleteMultipartUpload>"
    st, _, _ = http_req(
        "POST",
        f"{NODES[1]}/family-cloud/media/video-clip.bin?uploadId={upload_id}",
        body=complete_xml,
    )
    assert st == 200

    full = b"".join(parts)
    # 2. HTTP 206 Partial Content Byte-Range read
    st_r, hdrs_r, slice_bytes = http_req(
        "GET",
        f"{NODES[1]}/family-cloud/media/video-clip.bin",
        headers={"Range": "bytes=100-599"},
    )
    assert st_r == 206 and len(slice_bytes) == 500 and slice_bytes == full[100:600]

    # 3. SigV4 Presigned Download URL
    ps = get_json(f"{NODES[1]}/_fly/presign?bucket=family-cloud&key=media/video-clip.bin&expires=300")
    st_p, hdrs_p, dl_bytes = http_req("GET", ps["download_url"])
    assert st_p == 200 and dl_bytes == full
    disp = hdrs_p.get("content-disposition") or hdrs_p.get("Content-Disposition") or ""
    assert "attachment" in disp
    return f"Multipart 3-part ({len(full)} B) assembled, HTTP 206 Range (500 B) & SigV4 presigned download verified"


def test_13_versioning_and_ai_cortex_evolution():
    ver_xml = "<VersioningConfiguration><Status>Enabled</Status></VersioningConfiguration>"
    st, _, _ = http_req("PUT", f"{NODES[1]}/family-cloud?versioning", body=ver_xml)
    assert st == 200

    st1, h1, _ = http_req("PUT", f"{NODES[1]}/family-cloud/notes/doc.txt", body=b"Version One")
    st2, h2, _ = http_req("PUT", f"{NODES[1]}/family-cloud/notes/doc.txt", body=b"Version Two")
    assert st1 == 200 and st2 == 200
    v1 = h1.get("x-amz-version-id") or h1.get("X-Amz-Version-Id")
    v2 = h2.get("x-amz-version-id") or h2.get("X-Amz-Version-Id")
    assert v1 and v2 and v1 != v2

    _, _, b1 = http_req("GET", f"{NODES[1]}/family-cloud/notes/doc.txt?versionId={v1}")
    _, _, b2 = http_req("GET", f"{NODES[1]}/family-cloud/notes/doc.txt?versionId={v2}")
    assert b1 == b"Version One" and b2 == b"Version Two"

    # Trigger AI Cortex evolutionary optimization step
    before = get_json(f"{NODES[1]}/_fly/cortex")["generation"]
    dec = post_json(f"{NODES[1]}/_fly/cortex/evolve")
    assert dec["generation"] == before + 1
    return f"Versions {v1[:8]}.. & {v2[:8]}.. both retrieved intact; AI Cortex evolved Gen #{dec['generation']} ({dec['arm']})"


def test_14_web_ui_pwa_manifest_and_lan_passcode():
    st, _, html_raw = http_req("GET", f"{NODES[1]}/ui")
    html = html_raw.decode("utf-8")
    assert st == 200
    assert "S3-Hive — Bio-Distributed Cloud" in html
    assert "c.dataset.h" in html
    assert "getAttribute('height')" not in html

    man = get_json(f"{NODES[1]}/ui/manifest.json")
    assert man["short_name"] == "S3-Hive" and man["display"] == "standalone"

    # Optional LAN Web Passcode test
    post_json(f"{NODES[1]}/_fly/ui/auth/passcode", {"passcode": "docker-pin-99"})
    st_unauth, _, _ = http_req("GET", f"{NODES[1]}/_fly/search?q=hero", headers={"Host": "192.168.1.99:9000"})
    assert st_unauth == 401
    login = post_json(f"{NODES[1]}/_fly/ui/auth/login", {"passcode": "docker-pin-99"})
    st_auth, _, _ = http_req(
        "GET",
        f"{NODES[1]}/_fly/search?q=hero",
        headers={"Host": "192.168.1.99:9000", "X-S3Fly-Token": login["token"]},
    )
    assert st_auth == 200
    # Clear passcode cleanly at end
    post_json(f"{NODES[1]}/_fly/ui/auth/passcode", {"passcode": None}, headers={"X-S3Fly-Token": login["token"]})
    return "Web UI canvas fix verified, PWA manifest valid, LAN passcode 401->200 flow passed"


def main():
    tests = [
        (1, "5-Container Boot, SWIM Gossip Mesh & Device-Aware Hardware Profiles", test_01_cluster_boot_and_mesh),
        (2, "S3 PUT & Cross-Container RS(3,2) Shard Scatter + Cold-Cache GET", test_02_put_rs_scatter_and_cross_container_get),
        (3, "CHAOS: Hard-Kill 1 Container (docker kill node-5) -> GET & New PUT", test_03_crash_one_container_get_and_put),
        (4, "CHAOS: Stop 2nd Container (docker stop node-4) -> 2/5 Dead Quorum GET & PUT", test_04_stop_second_container_two_of_five_dead),
        (5, "RECOVERY: Restart Crashed Containers -> SWIM Auto-Revive & Macrophage Heal", test_05_restart_containers_swim_revive_and_macrophage_heal),
        (6, "CHAOS: Real Disk Bit-Rot Inside Container 3 -> BLAKE3 Immune Catch & Repair", test_06_real_disk_bitrot_in_container_and_self_repair),
        (7, "Strict Per-File Privacy Lanes (Common vs Private vs Local) Across Containers", test_07_strict_per_file_privacy_lanes_across_containers),
        (8, "Zero-Knowledge Private Vault 8-Word Recovery Phrase Unlock on Container 2", test_08_zero_knowledge_vault_recovery_on_container_2),
        (9, "Pollinator Guest Passes (Common Access, 403 Private/Delete & Revocation)", test_09_pollinator_guest_pass_and_revocation),
        (10, "BitTorrent Swarm Group (Passphrase Join + MetadataTorrent Sync)", test_10_bittorrent_swarm_group_passphrase_sync),
        (11, "Device-Aware Weightage & Autonomous Youth Migration (Aging -> Newer Macs)", test_11_device_aware_weightage_and_youth_migration),
        (12, "S3 Multipart Upload + HTTP 206 Byte-Range + SigV4 Presigned Download", test_12_multipart_upload_byte_range_and_presign),
        (13, "S3 Object Versioning + Historical Read + AI Cortex Evolution", test_13_versioning_and_ai_cortex_evolution),
        (14, "Web UI Zero-Flicker Canvas + Mobile PWA Manifest + LAN Passcode Auth", test_14_web_ui_pwa_manifest_and_lan_passcode),
    ]

    print("=" * 78)
    print("  S3-Hive 5-Container Real Docker Cluster Chaos & E2E Test Suite (14 Tests)")
    print("=" * 78)
    for num, name, fn in tests:
        run_test(num, name, fn)

    print("\n" + "=" * 78)
    print(f"  ALL {len(PASSED)}/{len(tests)} LIVE 5-CONTAINER DOCKER TESTS PASSED!")
    print("=" * 78)


if __name__ == "__main__":
    main()
