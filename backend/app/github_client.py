import requests

from backend.app.capabilites import GITHUB_CAPABILITIES

from .config import settings


class GitHubClient:

    def __init__(self):

        self.owner = settings.github_owner
        self.repo = settings.github_repo
        self.token = settings.github_token

        # ====================================================
        # CONFIGURATION VALIDATION
        # ====================================================

        if not self.owner or not self.repo:

            raise RuntimeError(
                "GITHUB_OWNER and GITHUB_REPO are not configured."
            )

        if not self.token:

            raise RuntimeError(
                "GITHUB_TOKEN is not configured."
            )

        self.base_url = (
            "https://api.github.com"
        )

        self.headers = {
            "Accept":
                "application/vnd.github+json",

            "Authorization":
                f"Bearer {self.token}",

            "X-GitHub-Api-Version":
                "2022-11-28",
        }

    # ========================================================
    # INTERNAL GET
    # ========================================================

    def _get(
        self,
        path: str,
        params: dict | None = None,
    ):

        url = (
            f"{self.base_url}{path}"
        )

        response = requests.get(
            url,
            headers=self.headers,
            params=params,
            timeout=15,
        )

        if not response.ok:

            raise RuntimeError(
                f"GitHub API error "
                f"{response.status_code}: "
                f"{response.text[:500]}"
            )

        return response.json()

    # ========================================================
    # REPOSITORY
    # ========================================================

    def repository(self):

        return self._get(
            f"/repos/"
            f"{self.owner}/"
            f"{self.repo}"
        )

    # ========================================================
    # REPOSITORY DETAILS
    # ========================================================

    def repository_details(self):

        return self.repository()

    # ========================================================
    # REPOSITORY VISIBILITY
    # ========================================================

    def repository_visibility(self):

        data = self.repository()

        return {
            "full_name":
                data.get(
                    "full_name"
                ),

            "visibility":
                data.get(
                    "visibility"
                ),

            "private":
                data.get(
                    "private"
                ),

            "public":
                not bool(
                    data.get(
                        "private",
                        False,
                    )
                ),

            "html_url":
                data.get(
                    "html_url"
                ),
        }

    # ========================================================
    # DEFAULT BRANCH
    # ========================================================

    def default_branch(self):

        data = self.repository()

        return {
            "id":
                data.get(
                    "id"
                ),

            "name":
                data.get(
                    "name"
                ),

            "full_name":
                data.get(
                    "full_name"
                ),

            "default_branch":
                data.get(
                    "default_branch"
                ),

            "html_url":
                data.get(
                    "html_url"
                ),
        }

    # ========================================================
    # COMMITS
    # ========================================================

    def commits(self):

        return self._get(
            f"/repos/"
            f"{self.owner}/"
            f"{self.repo}/commits",

            params={
                "per_page": 10,
            },
        )

    # ========================================================
    # ISSUES
    # ========================================================

    def issues(self):

        return self._get(
            f"/repos/"
            f"{self.owner}/"
            f"{self.repo}/issues",

            params={
                "state": "open",
                "per_page": 10,
            },
        )

    # ========================================================
    # PULL REQUESTS
    # ========================================================

    def pull_requests(self):

        return self._get(
            f"/repos/"
            f"{self.owner}/"
            f"{self.repo}/pulls",

            params={
                "state": "open",
                "per_page": 10,
            },
        )

    # ========================================================
    # BRANCHES
    # ========================================================

    def branches(self):

        return self._get(
            f"/repos/"
            f"{self.owner}/"
            f"{self.repo}/branches",

            params={
                "per_page": 100,
            },
        )

    # ========================================================
    # GITHUB ACTIONS WORKFLOWS
    # ========================================================

    def workflows(self):

        return self._get(
            f"/repos/"
            f"{self.owner}/"
            f"{self.repo}/actions/workflows"
        )