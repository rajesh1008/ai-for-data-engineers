# Deployment and publication notes

The kit is a teaching repository, not a production service. To publish it:

1. Create an empty public GitHub repository named `westbrook-kit`.
2. Copy the contents of this `code/` directory to the repository root.
3. Push; the workflow in `.github/workflows/ci.yml` runs the tests on Python 3.11 to 3.13.
4. Tag a release that matches the book edition (for example `v1.0.0-book`) so readers can check out
   the exact code the printed outputs came from.

Later chapters add a `docker-compose.yml` for the lakehouse lab (DuckDB plus MinIO) and a
`deploy/` directory for the gateway example. Those are recorded here as they land.
