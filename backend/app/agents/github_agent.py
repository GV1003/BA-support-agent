from .base import AgentResult
from ..github_client import GitHubClient


client = GitHubClient()


# ============================================================
# GITHUB AGENT
#
# Every capability returns explicit evidence.
#
# IMPORTANT:
#
# Zero results are STILL valid evidence.
#
# Example:
#
# 0 open issues
#
# is a valid GitHub answer, not an execution failure.
# ============================================================

def run(
    query: str,
    capability: str,
) -> AgentResult:

    try:

        # ====================================================
        # REPOSITORY
        # ====================================================

        if capability == "repository":

            data = client.repository()

            evidence = {
                "type": "github_repository",
                "name": data.get("full_name"),
                "description": data.get("description"),
                "private": data.get("private"),
                "visibility": data.get("visibility"),
                "default_branch": data.get(
                    "default_branch"
                ),
                "url": data.get("html_url"),
            }

            return AgentResult(
                agent="github_agent",
                capability=capability,
                success=True,
                summary=(
                    f"Repository "
                    f"{data.get('full_name')} is available."
                ),
                evidence=[evidence],
                confidence=1.0,
                raw_data=data,
            )

        # ====================================================
        # REPOSITORY DETAILS
        # ====================================================

        if capability == "repository_details":

            data = client.repository_details()

            evidence = {
                "type": "github_repository_details",
                "name": data.get("full_name"),
                "description": data.get("description"),
                "language": data.get("language"),
                "stars": data.get(
                    "stargazers_count"
                ),
                "forks": data.get(
                    "forks_count"
                ),
                "default_branch": data.get(
                    "default_branch"
                ),
                "visibility": data.get(
                    "visibility"
                ),
                "private": data.get(
                    "private"
                ),
                "open_issues": data.get(
                    "open_issues_count"
                ),
                "url": data.get(
                    "html_url"
                ),
            }

            return AgentResult(
                agent="github_agent",
                capability=capability,
                success=True,
                summary=(
                    "Repository details retrieved successfully."
                ),
                evidence=[evidence],
                confidence=1.0,
                raw_data=data,
            )

        # ====================================================
        # VISIBILITY
        # ====================================================

        if capability == "repository_visibility":

            data = client.repository_visibility()

            visibility = (
                data.get("visibility")
            )

            private = bool(
                data.get(
                    "private",
                    False,
                )
            )

            public = bool(
                data.get(
                    "public",
                    not private,
                )
            )

            evidence = {
                "type":
                    "github_repository_visibility",

                "full_name":
                    data.get(
                        "full_name"
                    ),

                "visibility":
                    visibility,

                "private":
                    private,

                "public":
                    public,

                "url":
                    data.get(
                        "html_url"
                    ),
            }

            return AgentResult(
                agent="github_agent",
                capability=capability,
                success=True,

                summary=(
                    "Repository visibility is "
                    f"{visibility or ('private' if private else 'public')}."
                ),

                evidence=[evidence],

                confidence=1.0,

                raw_data=data,
            )

        # ====================================================
        # DEFAULT BRANCH
        # ====================================================

        if capability == "default_branch":

            data = client.default_branch()

            branch_name = data.get(
                "default_branch"
            )

            evidence = {
                "type":
                    "github_default_branch",

                "name":
                    data.get(
                        "full_name"
                    ),

                "default_branch":
                    branch_name,

                "url":
                    data.get(
                        "html_url"
                    ),
            }

            return AgentResult(
                agent="github_agent",
                capability=capability,
                success=True,

                summary=(
                    f"The default branch is "
                    f"{branch_name}."
                ),

                evidence=[evidence],

                confidence=1.0,

                raw_data=data,
            )

        # ====================================================
        # COMMITS
        # ====================================================

        if capability == "commits":

            data = client.commits()

            commits = []

            for commit in data:

                commit_data = commit.get(
                    "commit",
                    {},
                )

                author_data = commit_data.get(
                    "author",
                    {},
                )

                commits.append(
                    {
                        "sha":
                            commit.get(
                                "sha"
                            ),

                        "message":
                            commit_data.get(
                                "message"
                            ),

                        "author":
                            author_data.get(
                                "name"
                            ),

                        "date":
                            author_data.get(
                                "date"
                            ),

                        "url":
                            commit.get(
                                "html_url"
                            ),
                    }
                )

            # IMPORTANT:
            # Even zero commits produces evidence.
            evidence = [
                {
                    "type":
                        "github_commits",

                    "count":
                        len(commits),

                    "commits":
                        commits,
                }
            ]

            return AgentResult(
                agent="github_agent",
                capability=capability,
                success=True,

                summary=(
                    f"Retrieved {len(commits)} commits."
                ),

                evidence=evidence,

                confidence=1.0,

                raw_data=data,
            )

        # ====================================================
        # ISSUES
        # ====================================================

        if capability == "issues":

            data = client.issues()

            issues = []

            for issue in data:

                issues.append(
                    {
                        "number":
                            issue.get(
                                "number"
                            ),

                        "title":
                            issue.get(
                                "title"
                            ),

                        "state":
                            issue.get(
                                "state"
                            ),

                        "url":
                            issue.get(
                                "html_url"
                            ),
                    }
                )

            # IMPORTANT:
            #
            # Always return one evidence object.
            #
            # If there are zero issues:
            #
            # {
            #     count: 0,
            #     issues: []
            # }
            #
            # This is still valid evidence.

            evidence = [
                {
                    "type":
                        "github_issues",

                    "count":
                        len(issues),

                    "issues":
                        issues,
                }
            ]

            return AgentResult(
                agent="github_agent",
                capability=capability,
                success=True,

                summary=(
                    f"Repository has "
                    f"{len(issues)} open issues."
                ),

                evidence=evidence,

                confidence=1.0,

                raw_data=data,
            )

        # ====================================================
        # PULL REQUESTS
        # ====================================================

        if capability == "pull_requests":

            data = client.pull_requests()

            pull_requests = []

            for pr in data:

                pull_requests.append(
                    {
                        "number":
                            pr.get(
                                "number"
                            ),

                        "title":
                            pr.get(
                                "title"
                            ),

                        "state":
                            pr.get(
                                "state"
                            ),

                        "url":
                            pr.get(
                                "html_url"
                            ),
                    }
                )

            # IMPORTANT:
            # Zero PRs is valid evidence.

            evidence = [
                {
                    "type":
                        "github_pull_requests",

                    "count":
                        len(pull_requests),

                    "pull_requests":
                        pull_requests,
                }
            ]

            return AgentResult(
                agent="github_agent",
                capability=capability,
                success=True,

                summary=(
                    f"Repository has "
                    f"{len(pull_requests)} open "
                    f"pull requests."
                ),

                evidence=evidence,

                confidence=1.0,

                raw_data=data,
            )

        # ====================================================
        # BRANCHES
        # ====================================================

        if capability == "branches":

            data = client.branches()

            branches = [
                {
                    "name":
                        branch.get(
                            "name"
                        ),

                    "protected":
                        branch.get(
                            "protected"
                        ),
                }

                for branch in data
            ]

            evidence = [
                {
                    "type":
                        "github_branches",

                    "count":
                        len(branches),

                    "branches":
                        branches,
                }
            ]

            return AgentResult(
                agent="github_agent",
                capability=capability,

                success=True,

                summary=(
                    f"Repository has "
                    f"{len(branches)} branches."
                ),

                evidence=evidence,

                confidence=1.0,

                raw_data=data,
            )

        # ====================================================
        # WORKFLOWS
        # ====================================================

        if capability == "workflows":

            data = client.workflows()

            workflows = data.get(
                "workflows",
                [],
            )

            workflow_data = [
                {
                    "id":
                        workflow.get(
                            "id"
                        ),

                    "name":
                        workflow.get(
                            "name"
                        ),

                    "state":
                        workflow.get(
                            "state"
                        ),

                    "path":
                        workflow.get(
                            "path"
                        ),

                    "url":
                        workflow.get(
                            "html_url"
                        ),
                }

                for workflow in workflows
            ]

            evidence = [
                {
                    "type":
                        "github_workflows",

                    "count":
                        len(workflow_data),

                    "workflows":
                        workflow_data,
                }
            ]

            return AgentResult(
                agent="github_agent",
                capability=capability,

                success=True,

                summary=(
                    f"Retrieved "
                    f"{len(workflow_data)} GitHub workflows."
                ),

                evidence=evidence,

                confidence=1.0,

                raw_data=data,
            )

        # ====================================================
        # UNKNOWN CAPABILITY
        # ====================================================

        return AgentResult(
            agent="github_agent",

            capability=capability,

            success=False,

            summary=(
                "Unsupported GitHub capability."
            ),

            evidence=[],

            confidence=0.0,

            error=(
                f"Unsupported capability: "
                f"{capability}"
            ),
        )

    except Exception as exc:

        return AgentResult(
            agent="github_agent",

            capability=capability,

            success=False,

            summary=(
                "GitHub operation failed."
            ),

            evidence=[],

            confidence=0.0,

            error=str(exc),
        )
