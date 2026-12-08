# Deployment Management

ServiceWatch provides a local deployment engine for
versioned applications served through Nginx.

The deployment target is isolated from the primary
infrastructure monitoring endpoint.

## Release structure

    /srv/servicewatch-demo/
        current -> releases/1.1.0
        releases/
            0.0.0/
            1.0.0/
            1.1.0/
            1.2.0/

Each release has independent application content,
health metadata and, for generated releases, a checksum.

## Deployment workflow

1. Read the versioned release artifact.
2. Validate its SHA-256 checksum.
3. Validate release metadata and version.
4. Acquire an exclusive deployment lock.
5. Identify the current working release.
6. Persist a running deployment record.
7. Verify existing application health.
8. Stage the new release.
9. Atomically switch the active symbolic link.
10. Verify application health and expected version.
11. Persist the final deployment result.

## Rollback

When post-deployment verification fails, ServiceWatch
restores the previous release through an atomic symbolic
link replacement.

The restored release is verified before the deployment
is marked as rolled back.

A failed rollback verification is recorded separately
and requires operator intervention.

## Deployment states

- Running
- Successful
- Failed
- Rolled back
- Rollback failed

An unsuccessful deployment returns a nonzero CLI exit
code even when automatic rollback succeeds.

## Artifact integrity

Release artifacts are validated against an expected
SHA-256 checksum.

The artifact format is restricted to bounded JSON
containing static application content and health metadata.

Checksums verify integrity against a supplied digest.
They do not independently establish artifact authenticity.

## Concurrency

An exclusive Linux file lock prevents concurrent
deployments to the same local deployment directory.

Release directories are not overwritten by the engine.

## Operating system permissions

Nginx configuration is installed by an administrator.

Normal deployment execution requires write access only
to the dedicated application release directory.

The deployment engine does not require root execution
or an Nginx restart.

## Build a release

    python -m scripts.build_release 1.0.0

## Deploy a release

    python -m scripts.deploy_release \
        artifacts/release-1.0.0.json \
        --checksum "$(cat artifacts/release-1.0.0.sha256)"

## Failure demonstration

    python -m scripts.build_release 1.2.0 --unhealthy

An intentionally unhealthy release verifies the
automatic rollback mechanism.

## API endpoints

    GET /api/v1/deployments
    GET /api/v1/deployments/statistics
    GET /api/v1/deployments/active
    GET /api/v1/deployments/{deployment_id}
    GET /api/v1/deployments/{deployment_id}/audit

Deployment APIs are read-only.

## Current limitations

- Deployments target a single local static application.
- Application health is represented by a demo endpoint.
- Release directories are not filesystem-enforced immutable.
- Artifact authenticity requires trusted checksums or signatures.
- Atomic link replacement does not guarantee zero downtime.
- Unhealthy releases may briefly serve traffic before rollback.
- Database and filesystem operations are not one transaction.
- Process crashes can leave unfinished deployment records.
- Release retention and crash reconciliation are not implemented.
- The local file lock does not coordinate multiple hosts.
- Deployment statistics aggregate records in memory.
