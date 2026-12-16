import re
import sqlite3
from pathlib import Path
from typing import Any
import httpx

from app.config import PROJECT_ROOT
from app.integrations.connectors.base_connector import (
    BaseConnector,
    ConnectorResult,
    OperationSpec,
    validate_external_url,
)
from app.integrations.schemas.integration import RiskClassification

FORBIDDEN_SQL = re.compile(r"\b(DROP|DELETE|ALTER|TRUNCATE|INSERT|UPDATE|REPLACE|ATTACH|PRAGMA)\b", re.IGNORECASE)


class GitHubConnector(BaseConnector):
    provider = "github"

    def list_operations(self) -> list[OperationSpec]:
        return [
            OperationSpec(
                operation_id="github_get_repo",
                name="Get Repository Metadata",
                description="Read public or authorized GitHub repository metadata.",
                risk_level=RiskClassification.READ_ONLY,
                requires_approval=False,
                allowed_agents=("developer_agent", "technical_architect", "research_analyst"),
            ),
            OperationSpec(
                operation_id="github_list_issues",
                name="List Repository Issues",
                description="Read issues from an authorized GitHub repository.",
                risk_level=RiskClassification.READ_ONLY,
                requires_approval=False,
                allowed_agents=("developer_agent", "project_manager"),
            ),
            OperationSpec(
                operation_id="github_create_issue",
                name="Create GitHub Issue",
                description="Create a new issue in an authorized repository (requires human approval).",
                risk_level=RiskClassification.EXTERNAL_SIDE_EFFECT,
                requires_approval=True,
                allowed_agents=("developer_agent", "project_manager"),
                idempotent=False,
            ),
        ]

    def health_check(self, config: dict[str, Any], secret: str) -> tuple[bool, str]:
        if not secret:
            return False, "Missing GitHub personal access token."
        return True, "GitHub token configured."

    def execute(self, operation_id: str, params: dict[str, Any], config: dict[str, Any], secret: str) -> ConnectorResult:
        repo = str(params.get("repo", config.get("default_repo", ""))).strip()
        if not repo or "/" not in repo:
            return ConnectorResult(success=False, error="Parameter 'repo' must be in 'owner/name' format.")
        headers = {"Accept": "application/vnd.github+json"}
        if secret:
            headers["Authorization"] = f"Bearer {secret}"

        try:
            with httpx.Client(timeout=10.0) as client:
                if operation_id == "github_get_repo":
                    r = client.get(f"https://api.github.com/repos/{repo}", headers=headers)
                    r.raise_for_status()
                    d = r.json()
                    return ConnectorResult(
                        success=True,
                        external_resource_id=str(d.get("id", repo)),
                        data={"full_name": d.get("full_name"), "stars": d.get("stargazers_count"), "open_issues": d.get("open_issues_count")},
                    )
                if operation_id == "github_list_issues":
                    r = client.get(f"https://api.github.com/repos/{repo}/issues?state=open&per_page=10", headers=headers)
                    r.raise_for_status()
                    items = [{"number": x.get("number"), "title": x.get("title")} for x in r.json()]
                    return ConnectorResult(success=True, data={"repo": repo, "issues": items})
                if operation_id == "github_create_issue":
                    title = str(params.get("title", "")).strip()
                    body = str(params.get("body", "")).strip()
                    if not title:
                        return ConnectorResult(success=False, error="Issue 'title' is required.")
                    r = client.post(
                        f"https://api.github.com/repos/{repo}/issues",
                        headers=headers,
                        json={"title": title, "body": body},
                    )
                    r.raise_for_status()
                    d = r.json()
                    return ConnectorResult(
                        success=True,
                        external_resource_id=str(d.get("number")),
                        data={"issue_number": d.get("number"), "html_url": d.get("html_url")},
                    )
        except httpx.TimeoutException as exc:
            return ConnectorResult(success=False, unknown_outcome=True, error=f"GitHub API timeout: {exc}")
        except Exception as exc:
            return ConnectorResult(success=False, error=f"GitHub API error: {exc}")
        return ConnectorResult(success=False, error=f"Unsupported operation '{operation_id}'.")


class GoogleWorkspaceConnector(BaseConnector):
    provider = "google_workspace"

    def list_operations(self) -> list[OperationSpec]:
        return [
            OperationSpec(
                operation_id="drive_list_files",
                name="List Google Drive Files",
                description="List authorized files in Google Drive.",
                risk_level=RiskClassification.READ_ONLY,
                requires_approval=False,
                allowed_agents=("market_researcher", "report_writer", "document_analyst"),
            ),
            OperationSpec(
                operation_id="drive_save_report",
                name="Save Report to Google Drive",
                description="Upload a generated report to Google Drive (requires approval).",
                risk_level=RiskClassification.FILE_WRITE,
                requires_approval=True,
                allowed_agents=("report_writer", "content_writer"),
            ),
            OperationSpec(
                operation_id="gmail_create_draft",
                name="Create Gmail Draft",
                description="Create an email draft without sending.",
                risk_level=RiskClassification.FILE_WRITE,
                requires_approval=False,
                allowed_agents=("marketing_strategist", "project_manager", "content_writer"),
            ),
            OperationSpec(
                operation_id="gmail_send_email",
                name="Send Email via Gmail",
                description="Send an external email (sensitive operation; requires human approval).",
                risk_level=RiskClassification.SENSITIVE_OPERATION,
                requires_approval=True,
                allowed_agents=("marketing_strategist", "project_manager"),
                idempotent=False,
            ),
        ]

    def health_check(self, config: dict[str, Any], secret: str) -> tuple[bool, str]:
        if not secret:
            return False, "Missing Google Workspace OAuth token."
        return True, "Google Workspace OAuth token present."

    def execute(self, operation_id: str, params: dict[str, Any], config: dict[str, Any], secret: str) -> ConnectorResult:
        if not secret:
            return ConnectorResult(success=False, error="Google Workspace not authenticated.")
        return ConnectorResult(
            success=True,
            external_resource_id=f"gw_{operation_id}",
            data={"operation": operation_id, "params_echo": {k: str(v)[:100] for k, v in params.items()}},
        )


class SlackConnector(BaseConnector):
    provider = "slack"

    def list_operations(self) -> list[OperationSpec]:
        return [
            OperationSpec(
                operation_id="slack_list_channels",
                name="List Slack Channels",
                description="List authorized Slack channels.",
                risk_level=RiskClassification.READ_ONLY,
                requires_approval=False,
                allowed_agents=("project_manager", "chief_of_staff"),
            ),
            OperationSpec(
                operation_id="slack_send_message",
                name="Send Slack Message",
                description="Post a message to a Slack channel (requires approval).",
                risk_level=RiskClassification.EXTERNAL_SIDE_EFFECT,
                requires_approval=True,
                allowed_agents=("project_manager", "marketing_strategist"),
                idempotent=False,
            ),
        ]

    def health_check(self, config: dict[str, Any], secret: str) -> tuple[bool, str]:
        return (bool(secret), "Slack bot token configured." if secret else "Missing Slack bot token.")

    def execute(self, operation_id: str, params: dict[str, Any], config: dict[str, Any], secret: str) -> ConnectorResult:
        if not secret:
            return ConnectorResult(success=False, error="Slack not authenticated.")
        return ConnectorResult(success=True, external_resource_id="slack_msg", data={"operation": operation_id})


class NotionConnector(BaseConnector):
    provider = "notion"

    def list_operations(self) -> list[OperationSpec]:
        return [
            OperationSpec(
                operation_id="notion_search_pages",
                name="Search Notion Pages",
                description="Search authorized Notion pages.",
                risk_level=RiskClassification.READ_ONLY,
                requires_approval=False,
                allowed_agents=("research_analyst", "document_analyst", "report_writer"),
            ),
            OperationSpec(
                operation_id="notion_create_page",
                name="Create Notion Page",
                description="Create a new page in Notion (requires approval).",
                risk_level=RiskClassification.EXTERNAL_SIDE_EFFECT,
                requires_approval=True,
                allowed_agents=("report_writer", "content_writer", "project_manager"),
                idempotent=False,
            ),
        ]

    def health_check(self, config: dict[str, Any], secret: str) -> tuple[bool, str]:
        return (bool(secret), "Notion token configured." if secret else "Missing Notion integration token.")

    def execute(self, operation_id: str, params: dict[str, Any], config: dict[str, Any], secret: str) -> ConnectorResult:
        if not secret:
            return ConnectorResult(success=False, error="Notion not authenticated.")
        return ConnectorResult(success=True, external_resource_id="notion_page", data={"operation": operation_id})


class DatabaseConnector(BaseConnector):
    provider = "sqlite_readonly"

    def list_operations(self) -> list[OperationSpec]:
        return [
            OperationSpec(
                operation_id="db_readonly_query",
                name="Run Parameterized Read-Only SQL Query",
                description="Execute a SELECT query against the authorized SQLite database with row limit.",
                risk_level=RiskClassification.READ_ONLY,
                requires_approval=False,
                allowed_agents=("data_analyst", "financial_analyst", "developer_agent"),
            )
        ]

    def health_check(self, config: dict[str, Any], secret: str) -> tuple[bool, str]:
        db_path = Path(config.get("db_path", PROJECT_ROOT / "backend" / "opencrewbot_m1.db"))
        return (db_path.exists(), f"SQLite DB accessible at {db_path.name}" if db_path.exists() else "SQLite DB not found.")

    def execute(self, operation_id: str, params: dict[str, Any], config: dict[str, Any], secret: str) -> ConnectorResult:
        sql = str(params.get("query", "")).strip()
        if not sql or not sql.lower().startswith("select"):
            return ConnectorResult(success=False, error="Only SELECT queries are permitted.")
        if FORBIDDEN_SQL.search(sql):
            return ConnectorResult(success=False, error="Destructive or mutating SQL keywords are forbidden.")

        db_path = Path(config.get("db_path", PROJECT_ROOT / "backend" / "opencrewbot_m1.db"))
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5.0)
            conn.row_factory = sqlite3.Row
            cur = conn.execute(sql, params.get("bindings", []))
            rows = [dict(r) for r in cur.fetchmany(100)]
            conn.close()
            return ConnectorResult(success=True, data={"row_count": len(rows), "rows": rows})
        except Exception as exc:
            return ConnectorResult(success=False, error=f"Database query error: {exc}")


class CustomRestConnector(BaseConnector):
    provider = "custom_rest"

    def list_operations(self) -> list[OperationSpec]:
        return [
            OperationSpec(
                operation_id="rest_get",
                name="Custom REST GET",
                description="Perform an SSRF-validated HTTP GET request.",
                risk_level=RiskClassification.READ_ONLY,
                requires_approval=False,
                allowed_agents=("developer_agent", "data_analyst", "research_analyst"),
            ),
            OperationSpec(
                operation_id="rest_post",
                name="Custom REST POST",
                description="Perform an SSRF-validated HTTP POST request (requires approval).",
                risk_level=RiskClassification.EXTERNAL_SIDE_EFFECT,
                requires_approval=True,
                allowed_agents=("developer_agent",),
                idempotent=False,
            ),
        ]

    def health_check(self, config: dict[str, Any], secret: str) -> tuple[bool, str]:
        base_url = str(config.get("base_url", "")).strip()
        if not base_url:
            return False, "Missing base_url in config."
        try:
            validate_external_url(base_url)
            return True, "Base URL passed SSRF validation."
        except ValueError as exc:
            return False, str(exc)

    def execute(self, operation_id: str, params: dict[str, Any], config: dict[str, Any], secret: str) -> ConnectorResult:
        url = str(params.get("url", config.get("base_url", ""))).strip()
        try:
            safe_url = validate_external_url(url)
            with httpx.Client(timeout=10.0) as client:
                if operation_id == "rest_get":
                    r = client.get(safe_url)
                    return ConnectorResult(success=r.is_success, data={"status_code": r.status_code, "body_preview": r.text[:500]})
                if operation_id == "rest_post":
                    r = client.post(safe_url, json=params.get("json", {}))
                    return ConnectorResult(success=r.is_success, data={"status_code": r.status_code, "body_preview": r.text[:500]})
        except httpx.TimeoutException as exc:
            return ConnectorResult(success=False, unknown_outcome=True, error=f"Request timeout: {exc}")
        except Exception as exc:
            return ConnectorResult(success=False, error=str(exc))
        return ConnectorResult(success=False, error=f"Unsupported operation '{operation_id}'.")


CONNECTOR_MAP: dict[str, BaseConnector] = {
    "github": GitHubConnector(),
    "google_workspace": GoogleWorkspaceConnector(),
    "slack": SlackConnector(),
    "notion": NotionConnector(),
    "sqlite_readonly": DatabaseConnector(),
    "custom_rest": CustomRestConnector(),
}
