# Custom Actions runner image

The optional ARC profile works with the upstream runner image. For a custom image, extend this Dockerfile in the private instance with the tools needed by its jobs. Keep workflow names, project-specific toolchains and package credentials there.

The **Build runner image** workflow runs on manual dispatch. It builds for Linux amd64 and arm64. Selecting **publish** uploads to GHCR with the commit SHA as the tag. Set the ARC scale set's runner image to that reference in the deployment and configure pull credentials if the package is private.
