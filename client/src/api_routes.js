
// General

const URL = "http://localhost:8895";
const STATUS_API = process.env.NODE_ENV === "production" ? "/api/status" : URL + "/api/status";
console.log(STATUS_API);
export async function get_status() {
    try {
        const res = await fetch(STATUS_API, { mode: 'cors' });
        const result_1 = await res.json();
        return result_1;
    } catch (error) {
        return console.warn(error);
    }
}

// UserInputs
const RESPOND_USERREQUEST_API = process.env.NODE_ENV === "production" ? "/api/userinput/submit" : URL + "/api/userinput/submit";
const PENDINGIDS_USERREQUEST_API = process.env.NODE_ENV === "production" ? "/api/userinput/pending" : URL + "/api/userinput/pending";
const SPECIFIC_USERREQUEST_PREFIX = process.env.NODE_ENV === "production" ? "/api/userinput/" : URL + "/api/userinput/";

export async function get_pending_userinputrequests() {
    try {
        const res = await fetch(PENDINGIDS_USERREQUEST_API, { mode: 'cors' });
        const result_1 = await res.json();
        var return_values = Object();
        return_values["pending"] = result_1.pending_requests;
        return_values["experiment_id_to_name"] = result_1.experiment_id_to_name;
        return return_values;
    } catch (error) {
        return console.warn(error);
    }
}

export function respond_to_userinputrequest(request_id, response, note) {
    return fetch(RESPOND_USERREQUEST_API, {
        method: 'POST',
        mode: 'cors',
        body: JSON.stringify({
            "request_id": request_id,
            "response": response,
            "note": note
        })
    });
}

// Experiments
const ALL_EXPERIMENT_IDS_API = process.env.NODE_ENV === "production" ? "/api/experiment/get_all_ids" : URL + "/api/experiment/get_all_ids";

const SPECIFIC_EXPERIMENT_API = process.env.NODE_ENV === "production" ? "/api/experiment/" : URL + "/api/experiment/";

export async function get_experiment_ids() {
    try {
        const res = await fetch(ALL_EXPERIMENT_IDS_API, { mode: 'cors' });
        const result_1 = await res.json();
        return result_1.experiment_ids;
    } catch (error) {
        return console.warn(error);
    }
}


export async function get_experiment_status(experiment_id) {
    try {
        const res = await fetch(SPECIFIC_EXPERIMENT_API + experiment_id, { mode: 'cors' });
        const result_1 = await res.json();
        return result_1;
    } catch (error) {
        return console.warn(error);
    }
}

const RESET_LAB_API = process.env.NODE_ENV === "production" ? "/api/experiment/reset_lab" : URL + "/api/experiment/reset_lab";

export async function reset_lab() {
    const res = await fetch(RESET_LAB_API, {
        method: "POST",
        mode: "cors",
    });
    return res.json();
}

const LAB_SETTINGS_API = process.env.NODE_ENV === "production" ? "/api/lab-settings" : URL + "/api/lab-settings";
const CONTROL_API_BASE = process.env.NODE_ENV === "production"
  ? "http://127.0.0.1:8894/api/control"
  : "http://127.0.0.1:8894/api/control";

export async function get_lab_idle() {
    const res = await fetch(LAB_SETTINGS_API + "/idle", { mode: "cors" });
    return res.json();
}

export async function clear_lab_occupancy() {
    const res = await fetch(LAB_SETTINGS_API + "/clear_occupancy", {
        method: "POST",
        mode: "cors",
    });
    return res.json();
}

export async function get_lab_preferences() {
    const res = await fetch(LAB_SETTINGS_API + "/preferences", { mode: "cors" });
    return res.json();
}

export async function put_lab_preferences(patch) {
    const res = await fetch(LAB_SETTINGS_API + "/preferences", {
        method: "PUT",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch || {}),
    });
    return res.json().then((data) => ({ ok: res.ok, status: res.status, data }));
}

export async function control_status() {
    const res = await fetch(CONTROL_API_BASE + "/status", { mode: "cors" });
    return res.json();
}

export async function control_backup() {
    const res = await fetch(CONTROL_API_BASE + "/backup", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: "{}",
    });
    return res.json().then((data) => ({ ok: res.ok, status: res.status, data }));
}

export async function control_refresh_definitions() {
    const res = await fetch(CONTROL_API_BASE + "/refresh-definitions", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: "{}",
    });
    return res.json().then((data) => ({ ok: res.ok, status: res.status, data }));
}

export async function control_nuclear(confirmDropDatabase, backupBeforeWipe = true) {
    const res = await fetch(CONTROL_API_BASE + "/nuclear", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            confirm_drop_database: confirmDropDatabase,
            backup_before_wipe: Boolean(backupBeforeWipe),
        }),
    });
    return res.json().then((data) => ({ ok: res.ok, status: res.status, data }));
}

export async function get_control_config() {
    const res = await fetch(CONTROL_API_BASE + "/config", { mode: "cors" });
    return res.json().then((data) => ({ ok: res.ok, status: res.status, data }));
}

export async function put_control_config(payload) {
    const res = await fetch(CONTROL_API_BASE + "/config", {
        method: "PUT",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
    });
    return res.json().then((data) => ({ ok: res.ok, status: res.status, data }));
}

export async function apply_control_profile(profileId) {
    const res = await fetch(CONTROL_API_BASE + "/profile/" + profileId, {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: "{}",
    });
    return res.json().then((data) => ({ ok: res.ok, status: res.status, data }));
}

const CANCEL_EXPERIMENT_API = process.env.NODE_ENV === "production" ? "/api/experiment/cancel/" : URL + "/api/experiment/cancel/";
const CANCEL_TASK_API = process.env.NODE_ENV === "production" ? "/api/task/cancel/" : URL + "/api/task/cancel/";

export async function cancel_experiment(experiment_id) {
    const res = await fetch(CANCEL_EXPERIMENT_API + experiment_id, {
        method: "GET",
        mode: "cors",
    });
    return res.json();
}

export async function cancel_task(task_id) {
    const res = await fetch(CANCEL_TASK_API + task_id, {
        method: "GET",
        mode: "cors",
    });
    return res.json();
}

const RESUME_EXPERIMENT_API = process.env.NODE_ENV === "production" ? "/api/experiment/" : URL + "/api/experiment/";

export async function resume_experiment(experiment_id, body) {
    const res = await fetch(RESUME_EXPERIMENT_API + experiment_id + "/resume", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
    });
    return res.json();
}

const COMPOSER_CATALOG_API = process.env.NODE_ENV === "production" ? "/api/submissions/composer/catalog" : URL + "/api/submissions/composer/catalog";

export async function get_composer_catalog() {
    const res = await fetch(COMPOSER_CATALOG_API, { method: "GET", mode: "cors" });
    return res.json();
}

// Devices

const PAUSE_DEVICE_API = process.env.NODE_ENV === "production" ? "/api/pause/" : URL + "/api/pause/";

export function request_device_pause(device_name) {
    return fetch(PAUSE_DEVICE_API + "request", {
        method: 'POST',
        mode: 'cors',
        body: JSON.stringify({
            "device_name": device_name
        })
    });
}

export function release_device_pause(device_name) {
    return fetch(PAUSE_DEVICE_API + "release", {
        method: 'POST',
        mode: 'cors',
        body: JSON.stringify({
            "device_name": device_name
        })
    });
}

const DEVICE_API = process.env.NODE_ENV === "production" ? "/api/device/" : URL + "/api/device/";

export async function get_device(device_name) {
    try {
        const res = await fetch(DEVICE_API + encodeURIComponent(device_name), { mode: 'cors' });
        const result_1 = await res.json();
        return result_1.data;
    } catch (error) {
        return console.warn(error);
    }
}

// Omit signal_names to get only the latest value of every signal the device has logged.
export async function get_device_signals(device_name, signal_names, hours) {
    try {
        const params = new URLSearchParams();
        (signal_names || []).forEach(name => params.append("signal", name));
        if (hours) {
            params.append("hours", hours);
        }
        const query = params.toString();
        const res = await fetch(
            DEVICE_API + encodeURIComponent(device_name) + "/signals" + (query ? "?" + query : ""),
            { mode: 'cors' }
        );
        const result_1 = await res.json();
        return result_1.data;
    } catch (error) {
        return console.warn(error);
    }
}

export async function get_device_verbose_log(device_name, lines) {
    try {
        const params = new URLSearchParams();
        if (lines) {
            params.append("lines", lines);
        }
        const query = params.toString();
        const res = await fetch(
            DEVICE_API + encodeURIComponent(device_name) + "/verbose-log" + (query ? "?" + query : ""),
            { mode: 'cors' }
        );
        const result_1 = await res.json();
        return result_1.data;
    } catch (error) {
        return console.warn(error);
    }
}

const LOGS_API = process.env.NODE_ENV === "production" ? "/api/logs" : URL + "/api/logs";

export async function get_launch_log_sources() {
    try {
        const res = await fetch(LOGS_API + "/sources", { mode: "cors" });
        const result = await res.json();
        return result.data;
    } catch (error) {
        return console.warn(error);
    }
}

export async function get_launch_log_tail(source_id, lines) {
    try {
        const params = new URLSearchParams();
        if (lines) {
            params.append("lines", lines);
        }
        const query = params.toString();
        const res = await fetch(
            LOGS_API + "/tail/" + encodeURIComponent(source_id) + (query ? "?" + query : ""),
            { mode: "cors" }
        );
        const result = await res.json();
        return result.data;
    } catch (error) {
        return console.warn(error);
    }
}

// Sample Positions
const SAMPLE_POSITIONS_API = process.env.NODE_ENV === "production" ? "/api/sample-positions" : URL + "/api/sample-positions";

export async function get_sample_position_racks() {
    try {
        const res = await fetch(SAMPLE_POSITIONS_API + "/racks", { mode: 'cors' });
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export function place_sample_in_position(position, { sample_id = null, sample_name = "" } = {}) {
    return fetch(SAMPLE_POSITIONS_API + "/place", {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            position,
            sample_id,
            sample_name,
        }),
    });
}

export function clear_sample_position(position) {
    return fetch(SAMPLE_POSITIONS_API + "/clear", {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            position,
        }),
    });
}

export function block_sample_position(position, { reason = null } = {}) {
    return fetch(SAMPLE_POSITIONS_API + "/block", {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            position,
            reason,
        }),
    });
}

export function unblock_sample_position(position) {
    return fetch(SAMPLE_POSITIONS_API + "/unblock", {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            position,
        }),
    });
}

export function unblock_all_sample_positions() {
    return fetch(SAMPLE_POSITIONS_API + "/unblock-all", {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({}),
    });
}

// Data exports
const DATA_API = process.env.NODE_ENV === "production" ? "/api/data" : URL + "/api/data";

/**
 * Build ?month=YYYY-MM or ?start=YYYY-MM-DD&end=YYYY-MM-DD for Data exports.
 * @param {string | { month?: string, start?: string, end?: string } | null} range
 */
export function dataWindowQuery(range = null) {
    const params = new URLSearchParams();
    if (range && typeof range === "object") {
        if (range.start && range.end) {
            params.set("start", range.start);
            params.set("end", range.end);
        } else if (range.month) {
            params.set("month", range.month);
        }
    } else if (typeof range === "string" && range) {
        params.set("month", range);
    }
    const query = params.toString();
    return query ? `?${query}` : "";
}

export async function get_data_window(range = null) {
    try {
        const res = await fetch(DATA_API + "/window" + dataWindowQuery(range), { mode: 'cors' });
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export async function get_data_reports() {
    try {
        const res = await fetch(DATA_API + "/reports", { mode: 'cors' });
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export async function get_data_report_rows(name) {
    try {
        const res = await fetch(
            DATA_API + "/reports/" + encodeURIComponent(name) + "/rows",
            { mode: 'cors' },
        );
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export async function refresh_data_report(name, range = null) {
    try {
        const res = await fetch(
            DATA_API + "/reports/" + encodeURIComponent(name) + "/refresh" + dataWindowQuery(range),
            { method: 'POST', mode: 'cors' },
        );
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export async function patch_data_report(name, body) {
    try {
        const res = await fetch(
            DATA_API + "/reports/" + encodeURIComponent(name),
            {
                method: 'PATCH',
                mode: 'cors',
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
            },
        );
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export async function create_data_report(body) {
    try {
        const res = await fetch(DATA_API + "/reports", {
            method: 'POST',
            mode: 'cors',
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export function dataReportCsvHref(name) {
    return DATA_API + "/reports/" + encodeURIComponent(name) + ".csv";
}

// Legacy month-scoped exports (still available for thin wrappers / older clients)
export async function get_sample_summary_rows(range = null) {
    try {
        const res = await fetch(DATA_API + "/sample_summary" + dataWindowQuery(range), { mode: 'cors' });
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export async function get_sample_report_rows(range = null) {
    try {
        const res = await fetch(DATA_API + "/sample_report" + dataWindowQuery(range), { mode: 'cors' });
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export async function get_powder_dosing_rows(range = null) {
    try {
        const res = await fetch(DATA_API + "/powder_dosing_actuals" + dataWindowQuery(range), { mode: 'cors' });
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export async function get_task_outcome_rows(range = null) {
    try {
        const res = await fetch(DATA_API + "/task_outcome_log" + dataWindowQuery(range), { mode: 'cors' });
        return await res.json();
    } catch (error) {
        return console.warn(error);
    }
}

export function dataDownloadHref(endpoint, range = null) {
    return DATA_API + endpoint + dataWindowQuery(range);
}

// Device control
const DEVICE_CONTROL_API = process.env.NODE_ENV === "production" ? "/api/device-control" : URL + "/api/device-control";
const DEVICE_CONTROL_FETCH_TIMEOUT_MS = 90000;

async function fetchDeviceControlJson(path, options = {}, timeoutMs = DEVICE_CONTROL_FETCH_TIMEOUT_MS) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
        const res = await fetch(DEVICE_CONTROL_API + path, {
            mode: 'cors',
            ...options,
            signal: controller.signal,
        });
        return await res.json();
    } catch (err) {
        if (err && err.name === 'AbortError') {
            throw new Error(`Device control request timed out after ${Math.round(timeoutMs / 1000)}s.`);
        }
        throw err;
    } finally {
        clearTimeout(timer);
    }
}

export async function get_device_control_catalog() {
    return await fetchDeviceControlJson("/catalog", {}, 15000);
}

export async function claim_device_control(device_name) {
    return await fetchDeviceControlJson("/claim", {
        method: 'POST',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ device_name }),
    });
}

export async function release_device_control(device_name, manual_task_id) {
    // Release is a quick Mongo update — don't leave the button on "Releasing…" for 90s.
    return await fetchDeviceControlJson("/release", {
        method: 'POST',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ device_name, manual_task_id }),
    }, 20000);
}

const DEVICE_CONTROL_READ_COMMANDS = new Set([
    "get_live_status",
    "get_temperature",
    "get_setpoint",
    "get_program_mode",
    "is_running",
    "is_door_open",
    "probe_plc",
    "get_state",
    "get_mass_in_mg",
]);

function deviceControlCommandTimeoutMs(command_name, params = {}) {
    // Slightly above the server RPC timeout so the browser is not first to abort.
    const withSlack = (budgetSec) => Math.ceil((budgetSec + 15) * 1000);
    if (DEVICE_CONTROL_READ_COMMANDS.has(command_name)) {
        return withSlack(12);
    }
    // Motions that block until they finish need a budget based on duration.
    if (command_name === "cw_motor" || command_name === "ccw_motor") {
        const rpm = Math.max(Number(params.rpm) || 1, 0.1);
        const revolutions = Math.max(Number(params.revolutions) || 0, 0);
        const motionSec = (revolutions / rpm) * 60;
        return withSlack(Math.max(120, motionSec * 1.5 + 60));
    }
    if (params.duration_seconds != null && params.duration_seconds !== "") {
        const duration = Math.max(Number(params.duration_seconds) || 0, 0);
        return withSlack(Math.max(60, duration * 1.5 + 30));
    }
    return DEVICE_CONTROL_FETCH_TIMEOUT_MS;
}

export async function execute_device_control_command(device_name, command_name, manual_task_id = null, params = {}) {
    return await fetchDeviceControlJson(
        "/command",
        {
            method: 'POST',
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ device_name, command_name, manual_task_id, params }),
        },
        deviceControlCommandTimeoutMs(command_name, params),
    );
}

// Mobile robot segment control
const ROBOT_CONTROL_API = process.env.NODE_ENV === "production" ? "/api/robot-control/mobile" : URL + "/api/robot-control/mobile";

export async function get_mobile_robot_catalog() {
    const res = await fetch(ROBOT_CONTROL_API + "/catalog", { mode: 'cors' });
    return await res.json();
}

export async function preview_mobile_robot_segment(segment_id, body) {
    const res = await fetch(ROBOT_CONTROL_API + "/preview/" + segment_id, {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
    });
    return await res.json();
}

export async function run_mobile_robot_segment(segment_id, body) {
    const res = await fetch(ROBOT_CONTROL_API + "/run/" + segment_id, {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
    });
    return await res.json();
}

// Prometheus BFT → DASH control
const BFT_CONTROL_API = process.env.NODE_ENV === "production" ? "/api/bft-control" : URL + "/api/bft-control";

// DASH workflow segment control
const DASH_CONTROL_API = process.env.NODE_ENV === "production" ? "/api/dash-control" : URL + "/api/dash-control";

export async function get_dash_control_catalog() {
    const res = await fetch(DASH_CONTROL_API + "/catalog", { mode: 'cors' });
    return await res.json();
}

export async function preview_dash_stages(body) {
    const res = await fetch(DASH_CONTROL_API + "/preview", {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
    });
    return await res.json();
}

export async function run_dash_stages(body) {
    const res = await fetch(DASH_CONTROL_API + "/run", {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
    });
    return await res.json();
}

export async function preview_dash_segment(segment_id, body) {
    const res = await fetch(DASH_CONTROL_API + "/preview/" + segment_id, {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
    });
    return await res.json();
}

export async function get_bft_control_catalog() {
    const res = await fetch(BFT_CONTROL_API + "/catalog", { mode: 'cors' });
    return await res.json();
}

export async function preview_bft_segment(segment_id, body) {
    const res = await fetch(BFT_CONTROL_API + "/preview/" + segment_id, {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
    });
    return await res.json();
}

export async function run_bft_segment(segment_id, body) {
    const res = await fetch(BFT_CONTROL_API + "/run/" + segment_id, {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
    });
    return await res.json();
}

export async function run_dash_segment(segment_id, body) {
    const res = await fetch(DASH_CONTROL_API + "/run/" + segment_id, {
        method: 'POST',
        mode: 'cors',
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
    });
    return await res.json();
}

// Submissions (recipes + single-device free-form)
const SUBMISSIONS_API = process.env.NODE_ENV === "production" ? "/api/submissions" : URL + "/api/submissions";

async function submissionsJson(res) {
    const data = await res.json();
    if (!res.ok) {
        data.http_status = res.status;
        if (!data.errors && !data.error) {
            data.errors = data.message || res.statusText;
        }
    }
    return data;
}

export async function get_submission_recipes() {
    const res = await fetch(SUBMISSIONS_API + "/recipes", { mode: "cors" });
    return submissionsJson(res);
}

export async function get_labman_loaded_powders() {
    const res = await fetch(SUBMISSIONS_API + "/labman/loaded-powders", {
        mode: "cors",
    });
    return submissionsJson(res);
}

export async function get_labman_quadrants() {
    const res = await fetch(SUBMISSIONS_API + "/labman/quadrants", {
        mode: "cors",
    });
    return submissionsJson(res);
}

export function powder_dosing_csv_template_url() {
    return SUBMISSIONS_API + "/powder-dosing/csv-template";
}

export async function parse_powder_dosing_csv(csvText) {
    const res = await fetch(SUBMISSIONS_API + "/powder-dosing/parse-csv", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ csv_text: csvText || "" }),
    });
    return submissionsJson(res);
}

export async function preview_submission_recipe(recipeId, body) {
    const res = await fetch(
        SUBMISSIONS_API + "/recipes/" + encodeURIComponent(recipeId) + "/preview",
        {
            method: "POST",
            mode: "cors",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body || {}),
        },
    );
    return submissionsJson(res);
}

export async function submit_submission_recipe(recipeId, body) {
    const res = await fetch(
        SUBMISSIONS_API + "/recipes/" + encodeURIComponent(recipeId) + "/submit",
        {
            method: "POST",
            mode: "cors",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body || {}),
        },
    );
    return submissionsJson(res);
}

export async function preview_submission_workflow(body) {
    const res = await fetch(SUBMISSIONS_API + "/workflow/preview", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
    });
    return submissionsJson(res);
}

export async function submit_submission_workflow(body) {
    const res = await fetch(SUBMISSIONS_API + "/workflow/submit", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
    });
    return submissionsJson(res);
}

export async function get_freeform_devices() {
    const res = await fetch(SUBMISSIONS_API + "/freeform/devices", { mode: "cors" });
    return submissionsJson(res);
}

export async function resolve_submission_samples(query, limit = 25) {
    const res = await fetch(SUBMISSIONS_API + "/samples/resolve", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, limit }),
    });
    return submissionsJson(res);
}

export async function create_submission_sample(body) {
    const res = await fetch(SUBMISSIONS_API + "/samples/create", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
    });
    return submissionsJson(res);
}

export async function create_freeform_job(body) {
    const res = await fetch(SUBMISSIONS_API + "/freeform/jobs", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
    });
    return submissionsJson(res);
}

export async function get_freeform_job(jobId) {
    const res = await fetch(
        SUBMISSIONS_API + "/freeform/jobs/" + encodeURIComponent(jobId),
        { mode: "cors" },
    );
    return submissionsJson(res);
}

export async function confirm_freeform_submission(body) {
    const res = await fetch(SUBMISSIONS_API + "/freeform/confirm", {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
    });
    return submissionsJson(res);
}

// Software / UI feedback (Slack DM; not lab channel alerts)
const FEEDBACK_API =
    process.env.NODE_ENV === "production"
        ? "/api/feedback"
        : URL + "/api/feedback";

export async function submit_feedback(message, page) {
    const res = await fetch(FEEDBACK_API, {
        method: "POST",
        mode: "cors",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            message: message || "",
            page: page || "",
        }),
    });
    return res.json();
}

