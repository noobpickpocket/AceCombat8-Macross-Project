--[[
  YF29ReplayTransform - Mission F<->G<->B Transformation Recorder & Replay Synchronizer
  Records live mission transformation state (form, clip, alpha, hover BlendSpace, gunpod auto-aim,
  DX leg missile bays, EMLB turret, 3D aircraft trajectory) at 12.5 Hz + instant edge capture,
  and synchronizes Post-Mission Replay & Replay Viewer playback via dual-lock
  (3D flight-path segment matching + AC8 WBP_Menu_Replay_000_C Gauge_01 timeline calibration).
  Supports pause, restart, rewind (L1), fast-forward (R1), speed changes (x0.5/x1/x2), and hidden HUD.
]]

local M = {}

local LOG_TAG = "[YF29Replay]"
local SAMPLE_INTERVAL = 0.08
local MAX_SAMPLES = 25000
local MATCH_RADIUS_SQ = 2500.0 * 2500.0
local PACK_FMT = "<" .. string.rep("f", 20)
local PACK_SIZE = string.packsize(PACK_FMT)

local SCRIPT_DIR = debug.getinfo(1, "S").source:match("^@(.+[\\/])")
local PERSIST_PATH = SCRIPT_DIR and (SCRIPT_DIR .. "../YF29ReplayLast.bin") or nil

local curSession = nil
local savedSessions = {}   -- ring buffer of up to 6 recent mission sessions in memory
local playback = nil       -- active replay playback state

local function log(msg)
    print(string.format("%s %s\n", LOG_TAG, tostring(msg)))
end

local function is_valid(o)
    if o == nil then return false end
    local ok, v = pcall(function() return o:IsValid() end)
    return ok and v == true
end

local function safe_addr(o)
    if not is_valid(o) then return 0 end
    local ok, a = pcall(function() return o:GetAddress() end)
    return (ok and type(a) == "number") and a or 0
end

local function map_key(actor)
    local ok, fn = pcall(function() return actor:GetFullName() end)
    if not (ok and type(fn) == "string") then return nil end
    return fn:match(" (/Game/Maps/[^: ]+):")
end

local function is_usable(track)
    return track ~= nil and #track >= 3 and (track[#track].t - track[1].t) >= 2.0
end

-- Persist latest usable mission session to disk so Replay Gallery playback works even after returning to menu
local function save_session_to_disk(sess)
    if (not PERSIST_PATH) or (not sess) or (not sess.map) or (not is_usable(sess.track)) or sess.persisted then
        return
    end
    local track = sess.track
    local tmp = PERSIST_PATH .. ".tmp"
    local f = io.open(tmp, "wb")
    if not f then return end
    local ok = f:write(string.format("YF29REP1 %d %s\n", #track, sess.map))
    if ok then
        for i = 1, #track do
            local s = track[i]
            ok = f:write(string.pack(
                PACK_FMT,
                s.t, s.x, s.y, s.z,
                s.form, s.clip, s.calpha,
                s.hlon, s.hlat, s.hph, s.hent,
                s.gaw, s.gdx, s.gdy, s.gdz,
                s.bay, s.emlb, s.ep, s.ey, s.gunFire or 0.0
            ))
            if not ok then break end
        end
    end
    local closed = f:close()
    if ok and closed then
        os.remove(PERSIST_PATH)
        if os.rename(tmp, PERSIST_PATH) then
            sess.persisted = true
            log(string.format("Saved replay track (%d samples, %.1fs, map=%s) to YF29ReplayLast.bin",
                #track, track[#track].t - track[1].t, tostring(sess.map)))
            return
        end
    end
    os.remove(tmp)
end

local function load_session_from_disk(wantMap)
    if (not PERSIST_PATH) or (not wantMap) then return nil end
    local f = io.open(PERSIST_PATH, "rb")
    if not f then return nil end
    local hdr = f:read("l")
    if not hdr or #hdr > 512 then f:close(); return nil end
    local countStr, mapStr = hdr:match("^YF29REP1 (%d+) (%S+)$")
    local count = tonumber(countStr)
    if (not count) or count < 3 or count > MAX_SAMPLES or mapStr ~= wantMap then
        f:close()
        return nil
    end
    local bytes = f:read(count * PACK_SIZE)
    f:close()
    if (not bytes) or (#bytes ~= count * PACK_SIZE) then return nil end
    local track = {}
    local off = 1
    for i = 1, count do
        local t, x, y, z, form, clip, calpha, hlon, hlat, hph, hent, gaw, gdx, gdy, gdz, bay, emlb, ep, ey, gf
        t, x, y, z, form, clip, calpha, hlon, hlat, hph, hent, gaw, gdx, gdy, gdz, bay, emlb, ep, ey, gf, off =
            string.unpack(PACK_FMT, bytes, off)
        if t ~= t or x ~= x or (i > 1 and t < track[i - 1].t) then return nil end
        track[i] = {
            t = t, x = x, y = y, z = z,
            form = math.floor(form + 0.5),
            clip = math.floor(clip + 0.5),
            calpha = calpha,
            hlon = hlon, hlat = hlat, hph = hph, hent = hent,
            gaw = gaw, gdx = gdx, gdy = gdy, gdz = gdz,
            bay = bay, emlb = emlb, ep = ep, ey = ey,
            gunFire = math.floor((gf or 0.0) + 0.5),
        }
    end
    if is_usable(track) then
        return { map = mapStr, track = track, fromDisk = true }
    end
    return nil
end

local function archive_session(sess)
    if not (sess and is_usable(sess.track)) then return end
    for i = 1, #savedSessions do
        if savedSessions[i] == sess then
            save_session_to_disk(sess)
            return
        end
    end
    savedSessions[#savedSessions + 1] = sess
    if #savedSessions > 6 then
        table.remove(savedSessions, 1)
    end
    save_session_to_disk(sess)
end

-- Project replay world position onto consecutive recorded segments to recover exact mission timestamp
local function match_position(track, pos, predicted, windowSec)
    local n = #track
    if n < 2 then return nil, nil end
    local first, last = 2, n
    if predicted ~= nil then
        local win = windowSec or 6.0
        local lo, hi = 1, n
        while lo < hi do
            local mid = (lo + hi) // 2
            if track[mid].t < (predicted - win) then lo = mid + 1 else hi = mid end
        end
        first = math.max(2, lo)
    end

    local bestT, bestErrSq = nil, nil
    local px, py, pz = pos.X, pos.Y, pos.Z
    for i = first, last do
        local a, b = track[i - 1], track[i]
        if predicted ~= nil and a.t > (predicted + (windowSec or 6.0)) then
            break
        end
        local dtSeg = b.t - a.t
        if dtSeg >= 0.0 and dtSeg <= 0.60 then
            local vx, vy, vz = b.x - a.x, b.y - a.y, b.z - a.z
            local lenSq = vx * vx + vy * vy + vz * vz
            local frac = 0.0
            if lenSq > 1.0 then
                frac = ((px - a.x) * vx + (py - a.y) * vy + (pz - a.z) * vz) / lenSq
                if frac < 0.0 then frac = 0.0 elseif frac > 1.0 then frac = 1.0 end
            end
            local ex = px - (a.x + vx * frac)
            local ey = py - (a.y + vy * frac)
            local ez = pz - (a.z + vz * frac)
            local errSq = ex * ex + ey * ey + ez * ez
            if errSq < MATCH_RADIUS_SQ then
                local candT = a.t + dtSeg * frac
                if (bestErrSq == nil) or (errSq < bestErrSq) then
                    bestT = candT
                    bestErrSq = errSq
                end
            end
        end
    end
    return bestT, bestErrSq
end

local function find_replay_gauge()
    local found = nil
    pcall(function()
        for _, img in ipairs(FindAllOf("Image") or {}) do
            if is_valid(img) and img:GetFName():ToString() == "Gauge_01" then
                local fn = img:GetFullName()
                if fn:find("Image /Engine/Transient.", 1, true) and fn:find(".WBP_Menu_Replay_000_C_", 1, true) then
                    found = img
                    break
                end
            end
        end
    end)
    return found
end

local function read_demo_dilation(actor, gameplay)
    local rate = 1.0
    pcall(function()
        if is_valid(gameplay) and gameplay:IsGamePaused(actor) then
            rate = 0.0
            return
        end
        local w = actor:GetWorld()
        local ws = is_valid(w) and w.PersistentLevel and w.PersistentLevel.WorldSettings or nil
        if is_valid(ws) and type(ws.DemoPlayTimeDilation) == "number" then
            local d = ws.DemoPlayTimeDilation
            if d >= 0.0 and d <= 16.0 then rate = d end
        end
    end)
    return rate
end

local function calibrate_clock(cand, progress, matchedT)
    local first = cand.firstCal
    if not first then
        cand.firstCal = { p = progress, t = matchedT }
        return
    end
    local dp = progress - first.p
    if math.abs(dp) < 0.004 or math.abs(matchedT - first.t) < 1.5 then
        return
    end
    local dur = (matchedT - first.t) / dp
    if dur < 3.0 or dur > 7200.0 then
        cand.firstCal = nil
        cand.fit = nil
        return
    end
    local startT = matchedT - progress * dur
    local fit = cand.fit
    if not fit then
        cand.fit = { start = startT, duration = dur, p = progress }
        return
    end
    if math.abs(progress - fit.p) < 0.004 then return end
    if math.abs(matchedT - (fit.start + progress * fit.duration)) > 0.45 then
        cand.firstCal = nil
        cand.fit = nil
        return
    end
    cand.clock = { start = startT, duration = dur }
end

local function interpolate_track(track, t)
    local n = #track
    if n == 0 then return nil end
    if t <= track[1].t then return track[1] end
    if t >= track[n].t then return track[n] end

    local lo, hi = 1, n
    while (hi - lo) > 1 do
        local mid = (lo + hi) // 2
        if track[mid].t <= t then lo = mid else hi = mid end
    end
    local a, b = track[lo], track[hi]
    local dt = b.t - a.t
    if dt < 1e-5 then return a end
    local f = (t - a.t) / dt
    if f < 0.0 then f = 0.0 elseif f > 1.0 then f = 1.0 end

    -- Across discrete form/clip boundaries, pick nearest side cleanly (no invalid morphing)
    if a.form ~= b.form or a.clip ~= b.clip then
        return (f < 0.5) and a or b
    end

    local phDiff = b.hph - a.hph
    if phDiff < -0.5 then phDiff = phDiff + 1.0 elseif phDiff > 0.5 then phDiff = phDiff - 1.0 end
    local hph = (a.hph + phDiff * f) % 1.0

    local dx = a.gdx + (b.gdx - a.gdx) * f
    local dy = a.gdy + (b.gdy - a.gdy) * f
    local dz = a.gdz + (b.gdz - a.gdz) * f
    local dl = math.sqrt(dx * dx + dy * dy + dz * dz)
    if dl > 1e-4 then dx, dy, dz = dx / dl, dy / dl, dz / dl else dx, dy, dz = 1.0, 0.0, 0.0 end

    return {
        t = t,
        form = a.form,
        clip = a.clip,
        calpha = a.calpha + (b.calpha - a.calpha) * f,
        hlon = a.hlon + (b.hlon - a.hlon) * f,
        hlat = a.hlat + (b.hlat - a.hlat) * f,
        hph = hph,
        hent = a.hent + (b.hent - a.hent) * f,
        gaw = a.gaw + (b.gaw - a.gaw) * f,
        gdx = dx, gdy = dy, gdz = dz,
        bay = a.bay + (b.bay - a.bay) * f,
        emlb = a.emlb + (b.emlb - a.emlb) * f,
        ep = a.ep + (b.ep - a.ep) * f,
        ey = a.ey + (b.ey - a.ey) * f,
        gunFire = (f < 0.5) and a.gunFire or b.gunFire,
    }
end

-- ============================================================================
-- Public API
-- ============================================================================

function M.record(plane, gameplay, st)
    if not (is_valid(plane) and is_valid(gameplay) and st ~= nil) then return end
    local okT, gameT = pcall(function() return gameplay:GetTimeSeconds(plane) end)
    if not (okT and type(gameT) == "number") then return end

    local pAddr = safe_addr(plane)
    if pAddr == 0 then return end

    if (curSession == nil) or (curSession.addr ~= pAddr) or (playback ~= nil) then
        archive_session(curSession)
        playback = nil
        curSession = {
            addr = pAddr,
            map = map_key(plane),
            track = {},
            persisted = false,
            lastForm = -1,
            lastClip = -1,
        }
    end

    local track = curSession.track
    if #track >= MAX_SAMPLES then return end

    local last = track[#track]
    local gfVal = st.gunFire or 0
    local edgeChange = (st.form ~= curSession.lastForm)
        or (st.clip ~= curSession.lastClip)
        or (gfVal ~= curSession.lastGunFire)
    if (not edgeChange) and last ~= nil and (gameT - last.t) < SAMPLE_INTERVAL then
        return
    end
    if last ~= nil and gameT < last.t then
        return
    end

    local okP, loc = pcall(function() return plane:K2_GetActorLocation() end)
    if not (okP and loc) then return end

    curSession.lastForm = st.form
    curSession.lastClip = st.clip
    curSession.lastGunFire = gfVal
    track[#track + 1] = {
        t = gameT,
        x = loc.X, y = loc.Y, z = loc.Z,
        form = st.form,
        clip = st.clip,
        calpha = st.calpha or 0.0,
        hlon = st.hlon or 0.0,
        hlat = st.hlat or 0.0,
        hph = st.hph or 0.0,
        hent = st.hent or 0.0,
        gaw = st.gaw or 0.0,
        gdx = st.gdx or 1.0, gdy = st.gdy or 0.0, gdz = st.gdz or 0.0,
        bay = st.bay or 0.0,
        emlb = st.emlb or 0.0,
        ep = st.ep or 0.0,
        ey = st.ey or 0.0,
        gunFire = st.gunFire or 0,
    }
end

function M.finalize()
    archive_session(curSession)
    playback = nil
end

function M.sample(replayPlane, now, gameplay)
    if not is_valid(replayPlane) then return nil end
    local rAddr = safe_addr(replayPlane)
    if rAddr == 0 then return nil end

    if (playback == nil) or (playback.addr ~= rAddr) then
        archive_session(curSession)
        local mKey = map_key(replayPlane)
        local cands = {}
        -- Prefer most recent matching in-memory session first
        for i = #savedSessions, 1, -1 do
            local s = savedSessions[i]
            if is_usable(s.track) and ((not mKey) or (s.map == mKey)) then
                cands[#cands + 1] = { track = s.track, live = true }
            end
        end
        if #cands == 0 then
            local diskSess = load_session_from_disk(mKey)
            if diskSess ~= nil then
                cands[#cands + 1] = { track = diskSess.track, live = false }
            end
        end
        playback = {
            addr = rAddr,
            map = mKey,
            cands = cands,
            activeCand = nil,
            gauge = nil,
            nextGaugeSearch = 0.0,
            lastClock = now,
            lastProgress = nil,
            curTime = nil,
            nextPosCheck = 0.0,
            logBoundDone = false,
            logClockDone = false,
        }
        log(string.format("Replay session started (map=%s, candidates=%d)", tostring(mKey), #cands))
    end

    local pb = playback
    if #pb.cands == 0 then return nil end

    local dt = (pb.lastClock > 0.0) and math.min(0.15, math.max(0.0, now - pb.lastClock)) or 0.016
    pb.lastClock = now

    -- 1. Try binding WBP_Menu_Replay_000_C -> Gauge_01 progress bar (at most 1Hz until found)
    if not is_valid(pb.gauge) and now >= pb.nextGaugeSearch then
        pb.nextGaugeSearch = now + 1.0
        pb.gauge = find_replay_gauge()
    end

    local progress = nil
    if is_valid(pb.gauge) then
        local okPr, pr = pcall(function() return pb.gauge.RenderTransform.Scale.X end)
        if okPr and type(pr) == "number" and pr == pr and pr >= 0.0 and pr <= 1.0 then
            progress = pr
        end
    end

    local okP, pos = pcall(function() return replayPlane:K2_GetActorLocation() end)
    if not (okP and pos) then return nil end

    -- 2. Acquire matching track candidate via 3D flight-path segment match
    if pb.activeCand == nil then
        if now < pb.nextPosCheck then return nil end
        pb.nextPosCheck = now + 0.15
        local bestCand, bestT, bestErr = nil, nil, nil
        for i = 1, #pb.cands do
            local c = pb.cands[i]
            local mt, errSq = match_position(c.track, pos, nil)
            if mt ~= nil and (bestErr == nil or errSq < bestErr) then
                bestCand, bestT, bestErr = c, mt, errSq
            end
        end
        if bestCand == nil then return nil end
        pb.activeCand = bestCand
        pb.curTime = bestT
        if progress ~= nil then
            calibrate_clock(bestCand, progress, bestT)
        end
        if not pb.logBoundDone then
            pb.logBoundDone = true
            log(string.format("Matched replay trajectory (%s, samples=%d, t0=%.2fs, err=%.1fm)",
                bestCand.live and "in-memory" or "disk", #bestCand.track, bestT, math.sqrt(bestErr) / 100.0))
        end
    end

    local cand = pb.activeCand
    local track = cand.track

    -- Detect rewind / fast-forward / restart scrub via progress bar jump
    local seeked = false
    if progress ~= nil and pb.lastProgress ~= nil then
        local dp = progress - pb.lastProgress
        if dp < -0.0005 or dp > 0.015 then
            seeked = true
        end
    end

    -- 3. Advance / resolve replay timestamp t
    local tNow = pb.curTime
    if cand.clock ~= nil and progress ~= nil then
        tNow = cand.clock.start + progress * cand.clock.duration
    else
        local dil = read_demo_dilation(replayPlane, gameplay)
        tNow = (tNow or track[1].t) + dt * dil
    end

    -- Periodic 3D trajectory drift correction (every 0.25s, or immediately on seek/rewind/before clock lock)
    if seeked or (cand.clock == nil and now >= pb.nextPosCheck) or (now >= pb.nextPosCheck) then
        pb.nextPosCheck = now + (cand.clock and 0.30 or 0.12)
        local win = seeked and nil or 8.0
        local mt = match_position(track, pos, seeked and nil or tNow, win)
        if mt == nil and (not seeked) then
            -- Fallback full-track search in case player jumped via restart or long fast-forward
            mt = match_position(track, pos, nil)
        end
        if mt ~= nil then
            if progress ~= nil and cand.clock == nil then
                calibrate_clock(cand, progress, mt)
                if cand.clock ~= nil and (not pb.logClockDone) then
                    pb.logClockDone = true
                    log(string.format("Calibrated Gauge_01 replay clock (start=%.2fs, dur=%.2fs)",
                        cand.clock.start, cand.clock.duration))
                end
            elseif progress ~= nil and cand.clock ~= nil then
                local pred = cand.clock.start + progress * cand.clock.duration
                local err = mt - pred
                if math.abs(err) <= 4.0 then
                    cand.clock.start = cand.clock.start + err * (seeked and 1.0 or 0.65)
                end
            end
            tNow = mt
        end
    end

    pb.lastProgress = progress
    pb.curTime = tNow
    return interpolate_track(track, tNow)
end

return M
