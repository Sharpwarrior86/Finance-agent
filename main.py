"""
AI Finance Credit Follow-Up Email Agent — Main Entry Point.

Provides CLI interface for:
- Running the full processing pipeline
- Starting the FastAPI server
- Starting the Streamlit dashboard
- Running both server and dashboard together
"""

import argparse
import logging
import sys
import subprocess
from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).resolve().parent

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("finance-agent")


def run_pipeline(source: str, dry_run: bool = True):
    """Run the full invoice processing pipeline."""
    from app.agents.email_agent import run_agent

    logger.info("=" * 60)
    logger.info("AI Finance Credit Follow-Up Email Agent")
    logger.info("=" * 60)
    logger.info(f"Source: {source}")
    logger.info(f"Mode: {'DRY RUN (simulation)' if dry_run else 'LIVE (sending emails)'}")
    logger.info("=" * 60)

    result = run_agent(source=source, dry_run=dry_run)

    logger.info("")
    logger.info("=" * 60)
    logger.info("PIPELINE RESULTS")
    logger.info("=" * 60)
    logger.info(f"  Processed:        {result.processed}")
    logger.info(f"  Emails Generated: {result.emails_generated}")
    logger.info(f"  Escalated:        {result.escalated}")
    logger.info(f"  Failed:           {result.failed}")
    logger.info(f"  Validation Errs:  {result.validation_errors}")
    logger.info("=" * 60)

    # Print generated email previews
    if result.details:
        logger.info("")
        logger.info("GENERATED EMAIL PREVIEWS:")
        logger.info("-" * 60)
        for detail in result.details:
            email = detail.get("email", {})
            logger.info(f"\n📧 Invoice: {detail.get('invoice_id', 'N/A')}")
            logger.info(f"   Subject: {email.get('subject', 'N/A')}")
            logger.info(f"   Tone:    {email.get('tone', 'N/A')} (Stage {email.get('stage', '?')})")
            logger.info(f"   Body:\n{email.get('body', 'N/A')}")
            logger.info("-" * 40)

    return result


def start_api():
    """Start the FastAPI server."""
    import uvicorn
    from app.utils.config import get_settings

    settings = get_settings()
    logger.info(f"Starting FastAPI server on {settings.api_host}:{settings.api_port}")

    uvicorn.run(
        "app.api.server:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
    )


def start_dashboard():
    """Start the React frontend."""
    logger.info(f"Starting Vite React frontend...")

    subprocess.run(
        ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"],
        cwd=str(PROJECT_ROOT / "frontend"),
    )


def main():
    parser = argparse.ArgumentParser(
        description="AI Finance Credit Follow-Up Email Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process invoices in dry-run mode (default)
  python main.py process --source data/sample_invoices.csv

  # Process invoices and actually send emails
  python main.py process --source data/sample_invoices.csv --live

  # Start the FastAPI server
  python main.py api

  # Start the React frontend
  python main.py dashboard

  # Start both API server and dashboard
  python main.py serve
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Process command
    process_parser = subparsers.add_parser("process", help="Process invoices")
    process_parser.add_argument(
        "--source", "-s",
        required=True,
        help="Path to the invoice data file (CSV, Excel, or SQLite)",
    )
    process_parser.add_argument(
        "--live",
        action="store_true",
        default=False,
        help="Send actual emails (default: dry-run mode)",
    )

    # API command
    subparsers.add_parser("api", help="Start FastAPI server")

    # Dashboard command
    subparsers.add_parser("dashboard", help="Start React frontend")

    # Serve command (both)
    subparsers.add_parser("serve", help="Start both API server and dashboard")

    args = parser.parse_args()

    if args.command == "process":
        source = args.source
        if not Path(source).is_absolute():
            source = str(PROJECT_ROOT / source)
        run_pipeline(source=source, dry_run=not args.live)

    elif args.command == "api":
        start_api()

    elif args.command == "dashboard":
        start_dashboard()

    elif args.command == "serve":
        logger.info("Starting API server and React frontend...")
        import time

        try:
            api_process = subprocess.Popen([sys.executable, "main.py", "api"])
            time.sleep(2)
            frontend_process = subprocess.Popen([sys.executable, "main.py", "dashboard"])
            
            # Wait for both processes
            api_process.wait()
            frontend_process.wait()
        except KeyboardInterrupt:
            logger.info("Shutting down servers...")
            api_process.terminate()
            frontend_process.terminate()

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
