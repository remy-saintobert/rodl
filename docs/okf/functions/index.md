# Functions

* [Reading a registry](reading-a-registry.md) - Read the *.rodl.yaml below folders and ROS packages into raw entries, with located diagnostics.
* [Computing values](computing-values.md) - What ${...} becomes: expressions, references through the caller, free content, number fields, parameters.
* [Describing a robot](describing-a-robot.md) - An instance resolved into one tree of links, frames and joints, checked, and written as its nominal URDF.
* [Executing a deployment](executing-a-deployment.md) - A deployment resolved into the drivers and controllers it runs, values replaced by writer, and written as robot.urdf, drivers.yaml, controllers.yaml and parameter files.
* [Simulating a deployment](simulating-a-deployment.md) - Generate the Gazebo SDF, write simulator metadata and validate the model with SDFormat when available.
* [Generating a ROS bundle](generating-a-bundle.md) - Generate and install a description package, self-contained apart from the ROS packages it refers to.
* [Launching a deployment](launching-a-deployment.md) - Start an installed bundle using the platform’s configuration.
* [Using the commands](using-the-commands.md) - Check, generate, export and inspect a registry from the command line.
* [Migrating a robot](migrating-a-robot.md) - A coding agent turns a vendor's description into RODL files with two skills and two scripts; the standard descriptions in ros/rodl_descriptions.
