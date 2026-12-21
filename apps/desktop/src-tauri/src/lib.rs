use std::{sync::Mutex, time::Duration};

use keyring::Entry;
use reqwest::{Client, RequestBuilder, Url};
use serde::{Deserialize, Serialize};
use tauri::{Manager, State};

#[derive(Default)]
struct AgentState {
    session: Mutex<Option<AgentSession>>,
    local: Mutex<rusqlite::Connection>,
}

impl AgentState {
    fn new(path: &std::path::Path) -> Result<Self, String> {
        let connection = rusqlite::Connection::open(path).map_err(|_| "local_database_error".to_string())?;
        connection.execute_batch("CREATE TABLE IF NOT EXISTS offline_queue (client_id TEXT PRIMARY KEY, resource TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS local_records (client_id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated_at TEXT NOT NULL);")
            .map_err(|_| "local_database_error".to_string())?;
        Ok(Self { session: Mutex::new(None), local: Mutex::new(connection) })
    }
}

#[derive(Serialize)]
struct SyncStatus { online: bool, queued: usize }

#[derive(Serialize, Deserialize)]
struct QueueItem { client_id: String, resource: String, payload: String }

fn pending_items(connection: &rusqlite::Connection) -> Result<Vec<QueueItem>, String> {
    let mut statement = connection.prepare("SELECT client_id, resource, payload FROM offline_queue ORDER BY created_at")
        .map_err(|_| "local_database_error".to_string())?;
    let rows = statement.query_map([], |row| Ok(QueueItem { client_id: row.get(0)?, resource: row.get(1)?, payload: row.get(2)? }))
        .map_err(|_| "local_database_error".to_string())?;
    rows.collect::<Result<Vec<_>, _>>().map_err(|_| "local_database_error".to_string())
}

fn queue_item(connection: &rusqlite::Connection, item: &QueueItem) -> Result<(), String> {
    connection.execute("INSERT OR IGNORE INTO offline_queue(client_id, resource, payload, created_at) VALUES (?1, ?2, ?3, ?4)",
        rusqlite::params![item.client_id, item.resource, item.payload, chrono_placeholder_now()])
        .map_err(|_| "local_database_error".to_string())?;
    Ok(())
}

#[tauri::command]
fn queue_offline_record(state: State<'_, AgentState>, client_id: String, resource: String, data: serde_json::Value) -> Result<SyncStatus, String> {
    if client_id.trim().is_empty() || client_id.len() > 128 || !["inventory", "stock-movements", "sales", "expenses", "employees"].contains(&resource.as_str()) {
        return Err("invalid_input".to_string());
    }
    let payload = serde_json::to_string(&data).map_err(|_| "invalid_input".to_string())?;
    let db = state.local.lock().map_err(|_| "local_database_error".to_string())?;
    queue_item(&db, &QueueItem { client_id, resource, payload })?;
    let queued = pending_items(&db)?.len();
    Ok(SyncStatus { online: false, queued })
}

#[tauri::command]
async fn sync_offline_queue(state: State<'_, AgentState>, client: State<'_, Client>) -> Result<SyncStatus, String> {
    let session = active_session(&state)?;
    let items = { let db = state.local.lock().map_err(|_| "local_database_error".to_string())?; pending_items(&db)? };
    let mut online = true;
    for item in items {
        let data: serde_json::Value = serde_json::from_str(&item.payload).map_err(|_| "local_database_error".to_string())?;
        let response = client.post(api_v1_url(&session, &format!("/accounting/sync/{}", item.resource)))
            .bearer_auth(&session.token).json(&serde_json::json!({"client_id": item.client_id, "data": data})).send().await;
        let response = match response { Ok(response) if response.status().is_success() => response, Ok(response) if response.status().as_u16() == 409 => return Err("sync_conflict_server_wins".to_string()), _ => { online = false; break; } };
        let _ = response;
        let db = state.local.lock().map_err(|_| "local_database_error".to_string())?;
        db.execute("DELETE FROM offline_queue WHERE client_id = ?1", [&item.client_id]).map_err(|_| "local_database_error".to_string())?;
    }
    let queued = { let db = state.local.lock().map_err(|_| "local_database_error".to_string())?; pending_items(&db)?.len() };
    Ok(SyncStatus { online, queued })
}

fn chrono_placeholder_now() -> String {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap_or_default().as_millis().to_string()
}

#[derive(Clone)]
struct AgentSession {
    api_base_url: String,
    token: String,
}

#[derive(Serialize)]
struct LoginInfo {
    email: String,
}

#[derive(Serialize, Deserialize)]
struct Device {
    id: String,
    name: String,
    status: String,
    created_at: String,
}

#[derive(Serialize, Deserialize)]
struct Command {
    id: String,
    name: String,
    status: String,
    device_id: Option<String>,
    created_at: String,
    result: Option<String>,
}

#[derive(Deserialize)]
struct ListResponse<T> {
    items: Vec<T>,
}

#[derive(Deserialize)]
struct LoginResponse {
    access_token: Option<String>,
    user: Option<LoginUser>,
}

#[derive(Deserialize)]
struct LoginUser {
    email: String,
}

#[derive(Serialize)]
struct Dashboard {
    devices: Vec<Device>,
    commands: Vec<Command>,
}

#[derive(Serialize)]
struct RegisterDeviceRequest<'a> {
    name: &'a str,
}

#[derive(Serialize)]
struct SyncStatementRequest<'a> {
    device_id: &'a str,
}

#[derive(Serialize)]
struct OwnerChatRequest<'a> {
    locale: &'a str,
    message: &'a str,
    conversation_id: Option<&'a str>,
}

#[derive(Serialize)]
struct AdvisorCommandRequest<'a> {
    name: &'a str,
    period: &'a str,
    locale: &'a str,
}

#[derive(Serialize)]
struct OwnerChatReply {
    conversation_id: String,
    content: String,
}

#[derive(Serialize, Deserialize)]
struct AccountingPreferences {
    business_type: String,
}

fn normalize_api_base_url(value: &str) -> Result<String, String> {
    let mut url = Url::parse(value.trim()).map_err(|_| "invalid_api_url".to_string())?;
    let host = url.host_str().unwrap_or_default();
    let is_local_http =
        url.scheme() == "http" && matches!(host, "localhost" | "127.0.0.1" | "[::1]");

    if (url.scheme() != "https" && !is_local_http)
        || !url.username().is_empty()
        || url.password().is_some()
        || url.query().is_some()
        || url.fragment().is_some()
    {
        return Err("invalid_api_url".to_string());
    }

    let path = url.path().trim_end_matches('/').trim_end_matches("/api/v1").to_string();
    url.set_path(&path);
    Ok(url.as_str().trim_end_matches('/').to_string())
}

fn api_v1_url(session: &AgentSession, path: &str) -> String {
    format!("{}/api/v1{path}", session.api_base_url)
}

fn session_entry() -> Result<Entry, String> {
    Entry::new("uz.finadvisor.agent", "session").map_err(|_| "internal_error".to_string())
}

fn save_session_token(token: &str) -> Result<(), String> {
    session_entry()?
        .set_password(token)
        .map_err(|_| "internal_error".to_string())
}

fn load_session_token() -> Result<Option<String>, String> {
    match session_entry()?.get_password() {
        Ok(token) => Ok(Some(token)),
        Err(keyring::Error::NoEntry) => Ok(None),
        Err(_) => Err("internal_error".to_string()),
    }
}

fn clear_session_token() -> Result<(), String> {
    session_entry()?
        .delete_password()
        .map_err(|_| "internal_error".to_string())
}

fn active_session(state: &AgentState) -> Result<AgentSession, String> {
    state
        .session
        .lock()
        .map_err(|_| "internal_error".to_string())?
        .clone()
        .ok_or_else(|| "not_authenticated".to_string())
}

fn map_request_error(error: reqwest::Error) -> String {
    if error.is_timeout() {
        "api_timeout".to_string()
    } else if error.is_connect() {
        "api_unreachable".to_string()
    } else {
        "network_error".to_string()
    }
}

async fn send_authenticated(
    session: &AgentSession,
    request: RequestBuilder,
) -> Result<reqwest::Response, String> {
    let response = request
        .bearer_auth(&session.token)
        .send()
        .await
        .map_err(map_request_error)?;

    if response.status() == reqwest::StatusCode::UNAUTHORIZED {
        return Err("session_expired".to_string());
    }
    if response.status() == reqwest::StatusCode::NOT_FOUND {
        return Err("device_not_found".to_string());
    }
    if response.status() == reqwest::StatusCode::FORBIDDEN {
        return Err("permission_denied".to_string());
    }
    if !response.status().is_success() {
        return Err("api_request_failed".to_string());
    }
    Ok(response)
}

#[tauri::command]
async fn login(
    state: State<'_, AgentState>,
    client: tauri::State<'_, Client>,
    api_base_url: String,
    email: String,
    password: String,
) -> Result<LoginInfo, String> {
    let api_base_url = normalize_api_base_url(&api_base_url)?;
    let response = client
        .post(format!("{api_base_url}/api/v1/auth/login"))
        .json(&serde_json::json!({ "email": email, "password": password }))
        .send()
        .await
        .map_err(map_request_error)?;

    if response.status() == reqwest::StatusCode::UNAUTHORIZED {
        return Err("invalid_credentials".to_string());
    }
    if response.status() == reqwest::StatusCode::UNPROCESSABLE_ENTITY {
        return Err("invalid_input".to_string());
    }
    if !response.status().is_success() {
        return Err("api_request_failed".to_string());
    }

    let auth: LoginResponse = response
        .json()
        .await
        .map_err(|_| "invalid_api_response".to_string())?;
    let token = auth
        .access_token
        .filter(|value| !value.trim().is_empty())
        .ok_or_else(|| "invalid_api_response".to_string())?;
    let email = auth
        .user
        .map(|user| user.email)
        .ok_or_else(|| "invalid_api_response".to_string())?;

    *state
        .session
        .lock()
        .map_err(|_| "internal_error".to_string())? = Some(AgentSession {
        api_base_url,
        token: token.clone(),
    });

    save_session_token(&token)?;

    Ok(LoginInfo { email })
}

#[tauri::command]
async fn load_dashboard(
    state: State<'_, AgentState>,
    client: State<'_, Client>,
) -> Result<Dashboard, String> {
    let session = active_session(&state)?;
    let devices_response = send_authenticated(
        &session,
        client.get(api_v1_url(&session, "/agent/devices")),
    )
    .await?;
    let commands_response = send_authenticated(
        &session,
        client.get(api_v1_url(&session, "/agent/commands")),
    )
    .await?;

    let devices = devices_response
        .json::<ListResponse<Device>>()
        .await
        .map_err(|_| "invalid_api_response".to_string())?
        .items;
    let commands = commands_response
        .json::<ListResponse<Command>>()
        .await
        .map_err(|_| "invalid_api_response".to_string())?
        .items;

    Ok(Dashboard { devices, commands })
}

#[tauri::command]
async fn get_accounting_preferences(
    state: State<'_, AgentState>,
    client: State<'_, Client>,
) -> Result<AccountingPreferences, String> {
    let session = active_session(&state)?;
    send_authenticated(
        &session,
        client.get(api_v1_url(&session, "/accounting/preferences")),
    )
    .await?
    .json::<AccountingPreferences>()
    .await
    .map_err(|_| "invalid_api_response".to_string())
}

#[tauri::command]
async fn update_accounting_preferences(
    state: State<'_, AgentState>,
    client: State<'_, Client>,
    business_type: String,
) -> Result<AccountingPreferences, String> {
    if !["goods", "services", "mixed"].contains(&business_type.as_str()) {
        return Err("invalid_input".to_string());
    }
    let session = active_session(&state)?;
    send_authenticated(
        &session,
        client
            .put(api_v1_url(&session, "/accounting/preferences"))
            .json(&AccountingPreferences { business_type }),
    )
    .await?
    .json::<AccountingPreferences>()
    .await
    .map_err(|_| "invalid_api_response".to_string())
}

#[tauri::command]
async fn register_device(
    state: State<'_, AgentState>,
    client: State<'_, Client>,
    name: String,
) -> Result<Device, String> {
    let name = name.trim();
    if name.is_empty() || name.chars().count() > 120 {
        return Err("invalid_device_name".to_string());
    }

    let session = active_session(&state)?;
    send_authenticated(
        &session,
        client
            .post(api_v1_url(&session, "/agent/devices"))
            .json(&RegisterDeviceRequest { name }),
    )
    .await?
    .json::<Device>()
    .await
    .map_err(|_| "invalid_api_response".to_string())
}

#[tauri::command]
async fn queue_statement_sync(
    state: State<'_, AgentState>,
    client: State<'_, Client>,
    device_id: String,
) -> Result<Command, String> {
    let session = active_session(&state)?;
    send_authenticated(
        &session,
        client
            .post(format!(
                "{}",
                api_v1_url(&session, "/agent/commands/sync-statement")
            ))
            .json(&SyncStatementRequest {
                device_id: &device_id,
            }),
    )
    .await?
    .json::<Command>()
    .await
    .map_err(|_| "invalid_api_response".to_string())
}

#[tauri::command]
async fn run_advisor_command(
    state: State<'_, AgentState>,
    client: State<'_, Client>,
    name: String,
    locale: String,
) -> Result<Command, String> {
    if ![
        "weekly_health_check",
        "competitor_update",
        "customer_feedback_summary",
    ]
    .contains(&name.as_str())
        || !["uz", "ru", "en"].contains(&locale.as_str())
    {
        return Err("invalid_input".to_string());
    }

    let period = if name == "weekly_health_check" {
        "week"
    } else {
        "month"
    };
    let session = active_session(&state)?;
    let command = send_authenticated(
        &session,
        client
            .post(api_v1_url(&session, "/agent/commands"))
            .json(&AdvisorCommandRequest {
                name: &name,
                period,
                locale: &locale,
            }),
    )
    .await?
    .json::<Command>()
    .await
    .map_err(|_| "invalid_api_response".to_string())?;
    if !["completed", "failed"].contains(&command.status.as_str())
        || (command.status == "completed"
            && !matches!(
                command.result.as_deref(),
                Some(result) if !result.trim().is_empty()
            ))
    {
        return Err("invalid_api_response".to_string());
    }
    Ok(command)
}

#[tauri::command]
async fn send_owner_chat(
    state: State<'_, AgentState>,
    client: State<'_, Client>,
    locale: String,
    message: String,
    conversation_id: Option<String>,
) -> Result<OwnerChatReply, String> {
    let message = message.trim();
    if message.is_empty() || message.chars().count() > 4000 || !["uz", "ru", "en"].contains(&locale.as_str()) {
        return Err("invalid_input".to_string());
    }
    let session = active_session(&state)?;
    let response = send_authenticated(&session, client.post(api_v1_url(&session, "/chat/stream"))
        .json(&OwnerChatRequest { locale: &locale, message, conversation_id: conversation_id.as_deref() })).await?;
    let conversation_id = response.headers().get("x-conversation-id").and_then(|value| value.to_str().ok())
        .ok_or_else(|| "invalid_api_response".to_string())?.to_string();
    let body = response.text().await.map_err(map_request_error)?;
    let mut content = String::new();
    for frame in body.split("\n\n") {
        let event = frame.lines().find_map(|line| line.strip_prefix("event: ")).unwrap_or("");
        let data = frame.lines().find_map(|line| line.strip_prefix("data: "));
        if let Some(data) = data {
            let value: serde_json::Value = serde_json::from_str(data).map_err(|_| "invalid_api_response".to_string())?;
            if event == "error" { return Err("api_request_failed".to_string()); }
            if event != "metadata" {
                if let Some(part) = value.get("text").and_then(serde_json::Value::as_str) { content.push_str(part); }
            }
        }
    }
    if content.trim().is_empty() { return Err("invalid_api_response".to_string()); }
    Ok(OwnerChatReply { conversation_id, content })
}

#[tauri::command]
fn logout(state: State<'_, AgentState>) -> Result<(), String> {
    *state
        .session
        .lock()
        .map_err(|_| "internal_error".to_string())? = None;
    clear_session_token()?;
    Ok(())
}

#[tauri::command]
fn restore_session(state: State<'_, AgentState>, api_base_url: String) -> Result<bool, String> {
    let token = match load_session_token()? {
        Some(value) => value,
        None => return Ok(false),
    };

    let normalized = normalize_api_base_url(&api_base_url)?;
    *state
        .session
        .lock()
        .map_err(|_| "internal_error".to_string())? = Some(AgentSession {
        api_base_url: normalized,
        token,
    });
    Ok(true)
}

pub fn run() {
    let _sentry = std::env::var("SENTRY_DSN")
        .ok()
        .filter(|dsn| !dsn.trim().is_empty())
        .map(|dsn| sentry::init((dsn, sentry::ClientOptions::default())));
    let client = Client::builder()
        .timeout(Duration::from_secs(15))
        .redirect(reqwest::redirect::Policy::none())
        .build()
        .expect("could not initialize the HTTP client");

    tauri::Builder::default()
        .setup(|app| {
            let path = app.path().app_data_dir()?.join("finadvisor.sqlite3");
            std::fs::create_dir_all(path.parent().expect("database parent"))?;
            app.manage(AgentState::new(&path).map_err(std::io::Error::other)?);
            Ok(())
        })
        .manage(client)
        .invoke_handler(tauri::generate_handler![
            login,
            load_dashboard,
            get_accounting_preferences,
            update_accounting_preferences,
            register_device,
            queue_statement_sync,
            run_advisor_command,
            send_owner_chat,
            logout,
            restore_session
            ,queue_offline_record, sync_offline_queue
        ])
        .run(tauri::generate_context!())
        .expect("error while running FinAdvisor Agent");
}

#[cfg(test)]
mod tests {
    use super::{normalize_api_base_url, pending_items, queue_item, QueueItem};

    #[test]
    fn accepts_https_and_local_development_urls() {
        assert_eq!(
            normalize_api_base_url(" https://api.finadvisor.uz/ ").unwrap(),
            "https://api.finadvisor.uz"
        );
        assert_eq!(
            normalize_api_base_url("http://127.0.0.1:8000/").unwrap(),
            "http://127.0.0.1:8000"
        );
        assert_eq!(
            normalize_api_base_url("https://api.finadvisor.uz/api/v1/").unwrap(),
            "https://api.finadvisor.uz"
        );
    }

    #[test]
    fn builds_versioned_api_urls() {
        let session = super::AgentSession {
            api_base_url: "https://api.finadvisor.uz".to_string(),
            token: "test-token".to_string(),
        };
        assert_eq!(
            super::api_v1_url(&session, "/agent/devices"),
            "https://api.finadvisor.uz/api/v1/agent/devices"
        );
    }

    #[test]
    fn rejects_insecure_remote_urls_and_embedded_credentials() {
        assert!(normalize_api_base_url("http://api.finadvisor.uz").is_err());
        assert!(normalize_api_base_url("https://user:password@example.com").is_err());
    }

    #[test]
    fn sqlite_queue_persists_items_and_deduplicates_client_ids() {
        let db = rusqlite::Connection::open_in_memory().unwrap();
        db.execute_batch("CREATE TABLE offline_queue (client_id TEXT PRIMARY KEY, resource TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL);").unwrap();
        let item = QueueItem { client_id: "stable-sale-1".into(), resource: "sales".into(), payload: r#"{"amount":"12"}"#.into() };
        queue_item(&db, &item).unwrap();
        queue_item(&db, &item).unwrap();
        let pending = pending_items(&db).unwrap();
        assert_eq!(pending.len(), 1);
        assert_eq!(pending[0].client_id, "stable-sale-1");
        assert_eq!(pending[0].payload, item.payload);
    }
}
