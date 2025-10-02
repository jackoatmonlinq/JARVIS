"""GitHub integration for JARVIS."""

import asyncio
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime

from github import Github, PullRequest, Repository
from github.GithubException import GithubException

from jarvis.config import settings


logger = logging.getLogger(__name__)


class GitHubIntegration:
    """GitHub integration for repository management and PR reviews."""

    def __init__(self):
        """Initialize GitHub integration."""
        self.client = None
        self.repo = None
        self._initialized = False

    async def initialize(self):
        """Initialize GitHub client."""
        if self._initialized:
            return

        token = settings.get_secret_value(settings.github_token)
        if not token:
            raise ValueError("GitHub token not configured")

        try:
            # Initialize PyGithub client
            self.client = Github(token)
            
            # Get repository
            self.repo = self.client.get_repo(settings.github_repo)
            
            # Verify access
            self.repo.get_branches()
            
            self._initialized = True
            logger.info(f"GitHub integration initialized for repo: {settings.github_repo}")
            
        except GithubException as e:
            logger.error(f"GitHub initialization failed: {e}")
            raise

    async def review_pull_request(self, pr_number: int) -> Dict[str, Any]:
        """Review a pull request."""
        if not self._initialized:
            await self.initialize()

        try:
            # Get pull request
            pr = self.repo.get_pull(pr_number)
            
            # Gather PR information
            pr_info = await self._analyze_pr(pr)
            
            # Run automated checks
            check_results = await self._run_pr_checks(pr)
            
            # Generate review
            review = self._generate_review(pr_info, check_results)
            
            # Post review comment
            await self._post_review(pr, review)
            
            return {
                "pr_number": pr_number,
                "title": pr.title,
                "author": pr.user.login,
                "status": "reviewed",
                "review": review,
                "checks": check_results
            }
            
        except Exception as e:
            logger.error(f"PR review failed: {e}")
            raise

    async def _analyze_pr(self, pr: PullRequest) -> Dict[str, Any]:
        """Analyze pull request details."""
        return {
            "number": pr.number,
            "title": pr.title,
            "description": pr.body or "",
            "author": pr.user.login,
            "base": pr.base.ref,
            "head": pr.head.ref,
            "files_changed": pr.changed_files,
            "additions": pr.additions,
            "deletions": pr.deletions,
            "commits": pr.commits,
            "created_at": pr.created_at.isoformat(),
            "updated_at": pr.updated_at.isoformat(),
            "mergeable": pr.mergeable,
            "files": await self._get_pr_files(pr)
        }

    async def _get_pr_files(self, pr: PullRequest) -> List[Dict[str, Any]]:
        """Get files changed in PR."""
        files = []
        for file in pr.get_files():
            files.append({
                "filename": file.filename,
                "status": file.status,
                "additions": file.additions,
                "deletions": file.deletions,
                "changes": file.changes,
                "patch": file.patch if hasattr(file, 'patch') else None
            })
        return files

    async def _run_pr_checks(self, pr: PullRequest) -> Dict[str, Any]:
        """Run automated checks on PR."""
        checks = {
            "code_quality": {"status": "pending", "issues": []},
            "tests": {"status": "pending", "coverage": 0},
            "security": {"status": "pending", "vulnerabilities": []},
            "performance": {"status": "pending", "metrics": {}},
            "documentation": {"status": "pending", "missing": []}
        }
        
        try:
            # Check file types
            files = pr.get_files()
            python_files = [f for f in files if f.filename.endswith('.py')]
            
            # Code quality check
            for file in python_files:
                if file.patch:
                    issues = self._check_code_quality(file.patch)
                    if issues:
                        checks["code_quality"]["issues"].extend(issues)
            
            checks["code_quality"]["status"] = "pass" if not checks["code_quality"]["issues"] else "fail"
            
            # Security check
            for file in files:
                if file.patch:
                    vulns = self._check_security(file.patch, file.filename)
                    if vulns:
                        checks["security"]["vulnerabilities"].extend(vulns)
            
            checks["security"]["status"] = "pass" if not checks["security"]["vulnerabilities"] else "fail"
            
            # Documentation check
            for file in python_files:
                if file.patch and "+def " in file.patch:
                    if not self._has_docstring(file.patch):
                        checks["documentation"]["missing"].append(file.filename)
            
            checks["documentation"]["status"] = "pass" if not checks["documentation"]["missing"] else "warning"
            
        except Exception as e:
            logger.error(f"PR checks failed: {e}")
        
        return checks

    def _check_code_quality(self, patch: str) -> List[str]:
        """Check code quality issues in patch."""
        issues = []
        
        # Simple checks for demonstration
        if "print(" in patch and not "logger" in patch:
            issues.append("Use logger instead of print statements")
        
        if "except:" in patch or "except Exception:" in patch:
            issues.append("Avoid bare except clauses")
        
        if "TODO" in patch or "FIXME" in patch:
            issues.append("Contains TODO/FIXME comments")
        
        # Check line length
        for line in patch.split("\n"):
            if line.startswith("+") and len(line) > 100:
                issues.append(f"Line too long: {line[:50]}...")
        
        return issues

    def _check_security(self, patch: str, filename: str) -> List[str]:
        """Check for security vulnerabilities."""
        vulnerabilities = []
        
        # Simple security checks
        dangerous_patterns = [
            ("eval(", "Avoid using eval()"),
            ("exec(", "Avoid using exec()"),
            ("__import__", "Dynamic imports can be dangerous"),
            ("pickle.loads", "Pickle can execute arbitrary code"),
            ("os.system", "Use subprocess instead of os.system"),
            ("shell=True", "Avoid shell=True in subprocess"),
        ]
        
        for pattern, message in dangerous_patterns:
            if pattern in patch:
                vulnerabilities.append(f"{filename}: {message}")
        
        # Check for hardcoded secrets
        if any(word in patch.lower() for word in ["password", "secret", "token", "api_key"]):
            if "=" in patch and '"' in patch:
                vulnerabilities.append(f"{filename}: Possible hardcoded secret")
        
        return vulnerabilities

    def _has_docstring(self, patch: str) -> bool:
        """Check if new functions have docstrings."""
        lines = patch.split("\n")
        for i, line in enumerate(lines):
            if line.startswith("+def ") or line.startswith("+class "):
                # Check next few lines for docstring
                for j in range(i + 1, min(i + 5, len(lines))):
                    if '"""' in lines[j] or "'''" in lines[j]:
                        return True
        return False

    def _generate_review(self, pr_info: Dict[str, Any], checks: Dict[str, Any]) -> Dict[str, Any]:
        """Generate review based on analysis."""
        review = {
            "summary": "",
            "approval_status": "PENDING",
            "comments": [],
            "suggestions": []
        }
        
        # Determine approval status
        critical_issues = (
            len(checks["security"]["vulnerabilities"]) > 0 or
            checks["code_quality"]["status"] == "fail"
        )
        
        if critical_issues:
            review["approval_status"] = "REQUEST_CHANGES"
            review["summary"] = "This PR requires changes before it can be merged."
        elif checks["documentation"]["status"] == "warning":
            review["approval_status"] = "COMMENT"
            review["summary"] = "This PR looks good but could benefit from improvements."
        else:
            review["approval_status"] = "APPROVE"
            review["summary"] = "This PR looks good and is ready to merge!"
        
        # Add specific comments
        if checks["code_quality"]["issues"]:
            review["comments"].append({
                "type": "code_quality",
                "message": "Code quality issues found:",
                "details": checks["code_quality"]["issues"]
            })
        
        if checks["security"]["vulnerabilities"]:
            review["comments"].append({
                "type": "security",
                "message": "Security concerns detected:",
                "details": checks["security"]["vulnerabilities"]
            })
        
        if checks["documentation"]["missing"]:
            review["suggestions"].append({
                "type": "documentation",
                "message": "Consider adding docstrings to:",
                "files": checks["documentation"]["missing"]
            })
        
        # Add statistics
        review["statistics"] = {
            "files_changed": pr_info["files_changed"],
            "lines_added": pr_info["additions"],
            "lines_removed": pr_info["deletions"],
            "commits": pr_info["commits"]
        }
        
        return review

    async def _post_review(self, pr: PullRequest, review: Dict[str, Any]):
        """Post review as PR comment."""
        try:
            # Format review as comment
            comment = self._format_review_comment(review)
            
            # Post comment
            pr.create_issue_comment(comment)
            
            logger.info(f"Posted review for PR #{pr.number}")
            
        except Exception as e:
            logger.error(f"Failed to post review: {e}")

    def _format_review_comment(self, review: Dict[str, Any]) -> str:
        """Format review as markdown comment."""
        comment = f"""## 🤖 JARVIS Automated Review

**Status:** {review['approval_status']}
**Summary:** {review['summary']}

### 📊 Statistics
- Files changed: {review['statistics']['files_changed']}
- Lines added: {review['statistics']['lines_added']}
- Lines removed: {review['statistics']['lines_removed']}
- Commits: {review['statistics']['commits']}
"""
        
        if review['comments']:
            comment += "\n### 🔍 Issues Found\n"
            for item in review['comments']:
                comment += f"\n**{item['type'].replace('_', ' ').title()}**\n"
                comment += f"{item['message']}\n"
                for detail in item['details']:
                    comment += f"- {detail}\n"
        
        if review['suggestions']:
            comment += "\n### 💡 Suggestions\n"
            for suggestion in review['suggestions']:
                comment += f"\n**{suggestion['type'].title()}**\n"
                comment += f"{suggestion['message']}\n"
                if 'files' in suggestion:
                    for file in suggestion['files']:
                        comment += f"- {file}\n"
        
        comment += "\n---\n*This review was generated automatically by JARVIS.*"
        
        return comment

    async def get_repository_stats(self) -> Dict[str, Any]:
        """Get repository statistics."""
        if not self._initialized:
            await self.initialize()

        try:
            return {
                "name": self.repo.name,
                "full_name": self.repo.full_name,
                "description": self.repo.description,
                "stars": self.repo.stargazers_count,
                "forks": self.repo.forks_count,
                "open_issues": self.repo.open_issues_count,
                "language": self.repo.language,
                "created_at": self.repo.created_at.isoformat(),
                "updated_at": self.repo.updated_at.isoformat(),
                "default_branch": self.repo.default_branch,
                "topics": self.repo.get_topics()
            }
        except Exception as e:
            logger.error(f"Failed to get repo stats: {e}")
            return {}

    async def shutdown(self):
        """Shutdown GitHub integration."""
        self._initialized = False
        if self.client:
            self.client.close()
        logger.info("GitHub integration shutdown")
