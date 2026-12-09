---
type: "Decision"
title: "Generating and installing a bundle"
description: "Publish selected outputs together and resolve package paths at installation."
tags: [bundle, assets, packaging]
status: draft
---

# Decision

Generate the complete package before publishing it. The writer stages files beside the destination so a generation or staging error preserves the previous package. Readers can identify a deployment by its folder. Resource groups are content-addressed in the namespace of the authoring entry.

The manifest records source document hashes under logical entry keys. This keeps private source paths out of the bundle while identifying the revision of each input. A generated package contains its data, except the files of ROS packages it keeps as references and depends on ([Files of ROS packages](package-resources.md)), and declares the build tool ament_cmake. An application that invokes generation during its own build owns the dependencies on the generator and its input packages.

The generated description package carries version `0.0.0` and unspecified maintainer and licence fields. The registry supplies neither package ownership nor a licence for its models. The manifest records the RODL generator version separately.
