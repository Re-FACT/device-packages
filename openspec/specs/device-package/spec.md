<!-- SPDX-License-Identifier: Apache-2.0
     Copyright 2026 The Weft Authors -->
# device-package Specification

## Purpose
A device package is one directory that holds everything needed to target one FPGA device with the OpenFPGA flow, plus a manifest (`device_package.json`) that says what each file is. A tool that gets a package needs no other input to synthesize, pack, place, route and generate a bitstream for a design on that device. This capability defines the layout, the manifest, the rules a package must follow, and the commands that create, check and use one. It does not change the architecture or bitstream formats, and it is not a package registry or download service; it holds no user designs, benchmarks or results.

Out of scope: several layouts in one package (R-7), generated fabric netlists (R-8), reading Liberty and SDF files in the flow (R-21).

Status: implemented are the manifest and its checks, the `license` of a file in `info --json` (R-9), the version range (R-31), compressed cached files (R-27), `weft package test` (R-43), with its schema (`python/weft/schemas/device_package_manifest.schema.json`), corners and timing-variable substitution (`--corner`), `read_device_package` and `report_device_package` in C++, `weft package check` and `weft package info` (R-40, R-50), the I/O map (`write_io_map`, `check_io_map`), `wdc_defaults`, `flow_defaults` (`vpr_options`, `yosys_options`, `bitstream`, and `app_options` with `defaults`, `read_only`, `hidden` and `allowed`, R-14b to R-14e), `device.bitstream`, the field `type`, `device.layout`, the `LICENSE` file, cached files with `weft_package.py cache`, and the netlist symbols. Not yet: `fabric_bitstream_paths` (R-28) and `pcf_config` (R-29) are accepted and checked, but the flow does not make or use them yet (kept as they are, decided 2026-12-14). The loader stops at its first error, so `check` gives the errors of the schema and at most one of the loader. Dropped (2026-12-14): `weft package create` (was R-41; the number is not reused) and `flow_defaults.openfpga_options`. Dropped (2026-12-02): a package as an archive with `pack` and `unpack` (was R-42), and `device_package` and `device_corner` in task files (was R-44 and a part of R-47): Weft has no task files, and a package is a directory.

Goals: one self-contained unit per device that can be copied, versioned, archived and checked; the same package works from the Python `Session`, the shell, the MCP server and the web app; a tool can tell, without running the flow, whether a package is complete and fits the installed OpenFPGA.

## Glossary

| Term | Meaning |
|------|---------|
| Device | One FPGA fabric: a fixed architecture and one fixed layout of it (for example `k4_N4_2x2`). |
| Package | The directory described here. |
| Manifest | `device_package.json` at the root of a package. |
| Type | The kind of a file in the package, for example `vpr_arch` or `yosys_cell_sim`. Types are listed in R-20. |
| Corner | One design corner of the device: a combination of process, voltage, temperature (PVT) and RC extraction corner for which the timing and power data are characterized, for example `ss_0p72v_125c_cworst`. |
| Package version | The version of this spec that the package follows (`format_version`). Not the version of the device. |

## Layout

```
<device_name>/
  device_package.json          manifest (required)
  README.md                    free text for people (optional)
  LICENSE                      text of the license of the package (required, R-9)
  arch/
    vpr_arch.xml               VPR architecture; timing values are variables, not numbers (R-22)
    openfpga_arch.xml          OpenFPGA architecture
    bitstream_setting.xml      bitstream settings
    simulation_setting.xml     simulation settings (optional)
    repack_constraints.xml     repack design constraints (optional)
    pin_constraints.xml        default pin constraints (optional)
    fabric_key.xml             fabric key (optional)
    tile_config.xml            tile config (optional)
    pcf_config.xml             custom PCF commands (optional, R-29)
    cell_library/              Verilog or SPICE cells the openfpga_arch refers to
  synthesis/
    synth_script.ys            Yosys script (or script template)
    techlib/                   cell_sim.v, adder, DSP, flip-flop and BRAM maps, *_bram.txt
    constraints/               default SDC, clock definitions (optional)
    defaults.wdc               default constraints of the device, in WDC (optional, R-26)
  bitstream/
    fabric_bitstream_paths.*   the path of each configuration bit of the fabric (optional, R-28)
    io_info.xml                I/O naming and location table
    io_map.csv                 I/O map: each I/O subtile, its fabric pin and its customer name (optional, R-25)
  corners/                     design corner files, one directory per corner (optional)
    <corner_name>/             for example tt_0p80v_25c_typ, ss_0p72v_125c_cworst, ff_0p88v_m40c_cbest
      timing_data.json         values of the vpr_arch.xml timing variables for this corner (R-22)
      rr_graph.bin             routing resource graph of the device at this corner (optional, R-27)
      router_lookahead.bin     router lookahead of this corner (optional, R-27)
      place_delay_lookup.bin   placement delay lookup of this corner (optional, R-27)
      timing/                  Liberty (.lib), SDF, delay tables: stored and checked only (R-21)
      power/                   power data for this corner (optional)
      corner.json              corner description: process, voltage, temperature, RC corner, notes (optional)
  reference/                   small reference design with its expected results (optional)
  views/
    netlist_symbols.svg        symbols of the netlist views of the web app (optional, R-52)
  CHECKSUMS.sha256             SHA-256 of every file except itself
```

Paths in the manifest are relative to the package root. Directories may be empty or absent when the device does not use that part.

## Manifest

`device_package.json` is validated by `python/weft/schemas/device_package_manifest.schema.json` (`weft package check`), and checked by the loader of the plugin (`plugins/weft/device_package.cpp`), which applies what a schema cannot say (`schemas/device_package.schema.json` is the schema of the answer of `report_device_package`, R-51).

```json
{
  "format_version": "1.0",
  "name": "k4_N4_2x2",
  "version": "0.3.1",
  "description": "K4 N4 tileable fabric, 2x2 core",
  "license": "Apache-2.0",
  "openfpga": { "min_version": "1.2.0", "max_version": null },
  "vtr": { "min_version": "9.0.0" },
  "timing_units": { "time": "ps", "capacitance": "fF", "resistance": "ohm" },
  "device": {
    "layout": "2x2",
    "lut_size": 4,
    "channel_width": 20,
    "bitstream": true,
    "tags": ["tileable", "bram", "dsp"]
  },
  "corners": {
    "default": "tt_0p80v_25c_typ",
    "list": [
      { "name": "tt_0p80v_25c_typ", "process": "tt", "voltage": 0.80, "temperature": 25, "rc": "typ" },
      { "name": "ss_0p72v_125c_cworst", "process": "ss", "voltage": 0.72, "temperature": 125, "rc": "cworst" }
    ]
  },
  "files": [
    { "type": "vpr_arch", "path": "arch/vpr_arch.xml" },
    { "type": "timing_data", "path": "corners/tt_0p80v_25c_typ/timing_data.json", "corner": "tt_0p80v_25c_typ" },
    { "type": "rr_graph", "path": "corners/tt_0p80v_25c_typ/rr_graph.bin", "corner": "tt_0p80v_25c_typ" },
    { "type": "openfpga_arch", "path": "arch/openfpga_arch.xml" },
    { "type": "bitstream_setting", "path": "arch/bitstream_setting.xml" },
    { "type": "yosys_script", "path": "synthesis/synth_script.ys" },
    { "type": "yosys_cell_sim", "path": "synthesis/techlib/cell_sim.v" },
    { "type": "yosys_adder_map", "path": "synthesis/techlib/adder_map.v" },
    { "type": "x_openfpga_script", "path": "reference/flow.openfpga" }
  ],
  "cache": { "vtr_version": "9.0.0", "key": "6464aea7...e8536" },
  "flow_defaults": {
    "vpr_options": { "constant_net_method": "route" },
    "yosys_options": { "read_verilog": ["-sv"], "dsp_map": ["-D DSP_A_MAXWIDTH=18"] },
    "bitstream": { "link_options": ["--sort_gsb_chan_node_in_edges"], "fabric_options": ["--compress_routing"], "fixups": ["pb_pin_fixup"] },
    "app_options": {
      "defaults": { "place.seed": 1 },
      "read_only": [
        { "name": "router.route_chan_width", "reason": "The device has a fixed channel width" }
      ]
    }
  }
}
```

## Requirements

### Requirement: R-1 Package form
A package SHALL be a directory with `device_package.json` at its root. A package that is sent as an archive is unpacked first, with any tool: Weft reads directories only.

#### Scenario: Valid package passes check
- **WHEN** `weft package check` is run on a valid package
- **THEN** it passes

### Requirement: R-2 Format version
`format_version` SHALL use `major.minor`. A tool MUST refuse a package with a higher major version than it knows. A higher minor version SHALL be accepted, and an unknown field at the root of the manifest SHALL be ignored with a warning (a field whose name starts with `x_` is the package's own and gives none). Inside the manifest, the objects that list their fields (`flow_defaults.app_options` and its `read_only` and `hidden` entries, R-14e, and `flow_defaults.bitstream`, R-14c) SHALL refuse an unknown field: the package does not load. An unknown field of another object (for example `device` or `corners`) SHALL be ignored without a warning. The warnings of a package are in `warnings` of the answer of `report_device_package`, and `read_device_package` writes them in the log.

#### Scenario: Bad format version
- **WHEN** `check` runs on a package with a `format_version` whose major is higher than the tool knows
- **THEN** it fails with a message that names the problem

#### Scenario: Higher minor version
- **WHEN** a package has a higher minor version and an unknown field at the root of the manifest
- **THEN** it is accepted
- **AND** a warning is given for the unknown field

#### Scenario: Unknown field of a closed object
- **WHEN** `flow_defaults.bitstream` or `flow_defaults.app_options` has a field it does not list
- **THEN** the package does not load and `check` fails

### Requirement: R-3 Package name
`name` SHALL match `[A-Za-z][A-Za-z0-9_]*` (capitals are allowed) and SHALL equal the directory name.

#### Scenario: Name differs from directory
- **WHEN** `name` does not equal the directory name or does not match the pattern
- **THEN** `check` fails with a message that names the problem

### Requirement: R-4 Package version
`version` SHALL be a semantic version of the device content. Any change of a file in the package that changes a flow result MUST raise it.

#### Scenario: Version field
- **WHEN** the manifest is validated against the schema
- **THEN** `version` is a semantic version

### Requirement: R-5 Paths and links
Every path in the manifest SHALL be relative, stay inside the package (no `..`, no absolute path) and exist. A package SHALL have no symbolic links at all, since Windows does not support them: `check` MUST fail on a link, even one that stays inside the package.

#### Scenario: Path with ..
- **WHEN** a manifest path contains `..`
- **THEN** `check` fails with a message that names the problem

#### Scenario: Missing file
- **WHEN** a manifest path does not exist
- **THEN** `check` fails

#### Scenario: Symbolic link inside the package
- **WHEN** the package holds a symbolic link that points inside the package
- **THEN** `check` fails

### Requirement: R-6 No unlisted files
A package SHALL contain no file that is not listed in `files`, other than `device_package.json`, `README.md`, `LICENSE` and `CHECKSUMS.sha256`. Unlike a design directory (design-directory R-6), a file whose name starts with a dot is not left out: a `.gitattributes` or a `.git` folder inside the package fails this rule, so a package kept in Git SHALL have them in a folder above it.

#### Scenario: Dot file
- **WHEN** the package holds `.gitattributes` at its root
- **THEN** `check` fails

#### Scenario: Extra file
- **WHEN** the package holds a file not listed in `files` and not one of the four exceptions
- **THEN** `check` fails with a message that names the problem

### Requirement: R-7 One layout
A package SHALL hold one layout. `device.layout` SHALL name a fixed layout (`<fixed_layout name=...>`) of the VPR architecture, and the size of the grid SHALL be read from it, not written again in the manifest. A device with another layout is another package. Several devices that share one architecture (device virtualization) are not covered yet.

#### Scenario: Layout not in the architecture
- **WHEN** `device.layout` is not a fixed layout of the VPR architecture
- **THEN** `check` fails with a message that names the problem

### Requirement: R-8 No generated fabric netlist
A package SHALL hold no generated fabric netlist (Verilog or SPICE). It is made by `write_fabric_verilog` from the architecture files. `check` MUST fail on a file in `files` that is a generated netlist, which it recognizes by the type: no type in R-20 allows one.

#### Scenario: Generated netlist listed
- **WHEN** `files` lists a generated fabric netlist
- **THEN** `check` fails

### Requirement: R-9 License
The manifest SHALL have a `license` field with an SPDX identifier (or `LicenseRef-<name>`) for the package as a whole, and the package SHALL have a `LICENSE` file at its root with the text of that license, as it has a `README.md`. A file in `files` MAY have its own `license` field only when it is copied unchanged from another project under another license (for example a techlib file of Yosys); it overrides the package license for that file. `info --json` SHALL show it, in the entry of the file in `files` (`license`, only for a file that has one). `check` MUST fail when the package `license` or the `LICENSE` file is missing. `create` SHALL ask for the license and MUST NOT guess it.

#### Scenario: Missing license
- **WHEN** a package has no `license` field or no `LICENSE` file
- **THEN** `check` fails

#### Scenario: File-level license
- **WHEN** a file in `files` has its own `license` field
- **THEN** `check` passes
- **AND** `info --json` shows it

### Requirement: R-10 Required types
A package MUST list exactly one file for each of the types `vpr_arch` and `openfpga_arch`, and at most one for `bitstream_setting` (a device that makes a bitstream MAY have none: the bitstream is then built without settings).

#### Scenario: Missing vpr_arch
- **WHEN** `files` has no `vpr_arch` file
- **THEN** `check` fails

### Requirement: R-11 Synthesis files
A package for a device with synthesis support MUST list a `yosys_script` and every techlib file that script reads. A script SHALL read techlib files through paths the tool resolves from the manifest, and SHALL NOT use absolute paths.

#### Scenario: Techlib file not listed
- **WHEN** a device has synthesis support and its script reads a techlib file that is not listed
- **THEN** the package does not meet this requirement

### Requirement: R-11a WDC synthesis line
A script that takes the synthesis commands of a WDC file SHALL have a line `${CONSTRAINT_SYNTHESIS}` right after its `hierarchy` command, where the design is elaborated and still has its RTL names (openspec/specs/wdc/spec.md R-24). A tool that runs the script without WDC SHALL replace it with nothing.

#### Scenario: Run without WDC
- **WHEN** a tool runs the script without a WDC file
- **THEN** `${CONSTRAINT_SYNTHESIS}` is replaced with nothing

### Requirement: R-12 Bitstream files
A package for a device with bitstream support MUST list the files needed by `build_architecture_bitstream`, `build_fabric_bitstream` and the fabric writers. These include `fabric_key`, `tile_config`, `repack_constraints`, and `pin_constraints` when the architecture needs them.

#### Scenario: Architecture needs a fabric key
- **WHEN** a device with bitstream support has a fabric that uses a key
- **THEN** the package lists a `fabric_key` file

### Requirement: R-13 Cell library
Files in `arch/cell_library/` that the OpenFPGA architecture refers to SHALL be found through the package, not through `OPENFPGA_PATH`.

#### Scenario: Cell lookup
- **WHEN** the OpenFPGA architecture refers to a cell in `arch/cell_library/`
- **THEN** it is found through the package and `OPENFPGA_PATH` is not used

### Requirement: R-14 Device facts
`device.layout`, `device.lut_size` and `device.channel_width` SHALL be facts about the files. `device.channel_width` is required, a number of tracks above 0: a session that uses the package routes at that width, which it cannot change (a package without it does not load). `check` (R-40) SHALL compare them with the VPR architecture and report a mismatch (a layout that is not a fixed layout of the architecture, a LUT size that its blocks do not have). It SHALL read the architecture with the variables replaced by the values of the default corner.

#### Scenario: LUT size mismatch
- **WHEN** `device.lut_size` is a LUT size that the blocks of the architecture do not have
- **THEN** `check` reports a mismatch

#### Scenario: Missing channel width
- **WHEN** a package has no `device.channel_width`
- **THEN** it does not load

### Requirement: R-14b VPR flow defaults
`flow_defaults.vpr_options` SHALL map flags of VPR, without their dashes, to values (text, numbers or true/false): the options that the reference flow of the package gives to VPR, for example `{"constant_net_method": "route"}`. A session that uses the package SHALL set them as application options, found by their VPR flag (`vpr_flag` of `report_app_option --json`), before it reads the architectures. A value that the flow refuses MUST stop the use of the package. These entries SHALL NOT be set: `device` and `route_chan_width`, which `device.layout` and `device.channel_width` give (they are told when they say otherwise), `circuit_format`, which is not set as an option, and a flag that the flow does not know (told). `circuit_format` SHALL say the format of the netlist that synthesis writes for the device: `eblif` makes it extended BLIF (`<top>.eblif`, with `.param` and `.attr` for DSP and memory cells), any other value or none makes it BLIF (`<top>.blif`). The flow reads the format of a netlist from its extension, so the entry has no other effect.

#### Scenario: Options set
- **WHEN** a session reads a package with `{"constant_net_method": "route"}` in `flow_defaults.vpr_options`
- **THEN** the application option with that VPR flag is set before the architectures are read

#### Scenario: Refused value
- **WHEN** the flow refuses a value in `flow_defaults.vpr_options`
- **THEN** the use of the package stops

#### Scenario: Entry that is not set
- **WHEN** `flow_defaults.vpr_options` has `route_chan_width`
- **THEN** it is not set
- **AND** it is told when it differs from `device.channel_width`

### Requirement: R-14e App option rules
`flow_defaults.app_options` MAY give, by the name of the application option (`<owner>.<word>`, such as `place.seed`, never a VPR flag), what the device does with it, in four parts, each of which MAY be missing:
- `defaults`: an object that maps an option to the value that a session that uses the package gives it, before the architectures are read. The value SHALL be of the type of the option and one of its choices if it has any. The person MAY change it afterwards, unless the option is fixed by one of the parts below.
- `read_only`: a list of objects `{"name", "reason", "value"}`. The option is fixed for this device. `reason` is text of 1 to 200 characters that says why, and `value` (optional) is the value that it is fixed to, set as in `defaults`; without it the option keeps the value that it has when the package is read.
- `hidden`: a list of objects `{"name", "value", "reason"}`. The device does not offer the option at all, and it is not recognised (see below). Its value comes only from the package: `value` (required) is the value that the option is given when the package is read (false for a switch, `none` for a choice, 0 for a number, as the option allows), and nothing else assigns one. `reason` says why the device does not offer it; it is kept for `check`, `weft package info` and the person who writes the package, since nothing in a session shows it.
- `allowed`: a list of option names, the other way to say the same: only these options are offered by the device and shown by the panel of the options. Every other option is treated as hidden: it is not recognised, and its value can only come from the package (from `defaults`, or from the `value` of `read_only`, else it keeps the value that it has). An option of `allowed` that is also in `read_only` SHALL be recognised and SHALL stay read only, as in any other package.

`hidden` and `allowed` MUST NOT both be defined: `check` fails, and so does the use of the package, and the message names both. A package defines neither, one, or the other.

A read only option is fixed: a change of it by `set_app_option`, `reset_app_option`, the tool `set_option`, the console or the panel of the options SHALL be refused with its reason, and its value SHALL NOT change; `report_app_option` lists it with its value.

A hidden option, and every option that is not in `allowed` when `allowed` is defined, SHALL NOT be recognised in a session of the package. `report_app_option` SHALL NOT list it, with or without `--name`, `--changed` and `--json`: a call with its name gives the error of an option that does not exist ("Application option 'router.flat_routing' does not exist"), and a call with no name lists the other options only. `set_app_option` and `reset_app_option` SHALL give the same error, and so SHALL the console, the tools (`list_options`, `describe_option` and `set_option`) and the panel of the options. Only the package assigns its value, when it is read, and it still takes part in the flow with that value.

`check` MUST fail on: a name that is not an application option of the form `<owner>.<word>`, a value that is not of the type of the option or not one of its choices, a missing or empty `reason`, a missing `value` in `hidden`, an `allowed` that is not a list of at least one name, `hidden` and `allowed` together, a name that is in more than one of `defaults`, `read_only` and `hidden` (one option has one rule; the exception is `defaults` and `read_only` together when the entry of `read_only` has no `value`), a name twice in one part, an option in `defaults` and in `flow_defaults.vpr_options` (R-14b), and any other key of `app_options` or of an entry. A name that no option of the build has SHALL be told, not refuse the package. A `read_only` entry for an option that `allowed` does not list SHALL be told: the option is fixed and not shown. The options that `device` and the corner already give (`router.route_chan_width`, `general.device_layout` and the cached files, R-14 and R-27) are read only without an entry; an entry for one of them SHALL be told and have no effect, and they are shown only if `allowed` is not defined or lists them.

#### Scenario: Default of the device
- **WHEN** a session reads a package with `{"defaults": {"place.seed": 4}}`
- **THEN** `place.seed` is 4 before the architectures are read
- **AND** the person can set it to another value

#### Scenario: Read only with a value
- **WHEN** a package has `{"read_only": [{"name": "router.max_router_iterations", "value": 60, "reason": "The device was checked at 60"}]}`
- **THEN** the option is 60 after the package is read
- **AND** `set_app_option --name router.max_router_iterations --value 80` is refused with "The device was checked at 60"

#### Scenario: Read only without a value
- **WHEN** an entry of `read_only` has no `value`
- **THEN** the option keeps the value that it has when the package is read, and cannot be changed

#### Scenario: Hidden option
- **WHEN** a package has `{"hidden": [{"name": "router.flat_routing", "value": false, "reason": "No flat routing on this device"}]}`
- **THEN** `router.flat_routing` is false after the package is read, and the panel does not show it
- **AND** `report_app_option --name router.flat_routing` and `set_app_option --name router.flat_routing --value true` give the error of an option that does not exist

#### Scenario: Hidden option needs its value
- **WHEN** an entry of `hidden` has no `value`
- **THEN** `check` fails and names the option

#### Scenario: Allowed options only
- **WHEN** a package has `{"allowed": ["place.seed", "router.max_router_iterations"], "defaults": {"router.flat_routing": false}}`
- **THEN** only those two options are offered and shown by the panel
- **AND** `router.flat_routing` is false after the package is read, and every other option has its own default
- **AND** `report_app_option` lists those two and no other, and `set_app_option` for any option that is not in `allowed` gives the error of an option that does not exist

#### Scenario: Allowed and read only
- **WHEN** an option of `allowed` is also in `read_only` with a `reason`
- **THEN** it is shown, read only, with that reason, and cannot be changed

#### Scenario: Hidden and allowed together
- **WHEN** a package defines `hidden` and `allowed`
- **THEN** `check` fails with a message that names both
- **AND** `read_device_package` refuses the package with the same message

#### Scenario: One rule for an option
- **WHEN** an option is in `defaults` and in `hidden`, or in `read_only` and in `hidden`
- **THEN** `check` fails and names the option

#### Scenario: Two defaults for one option
- **WHEN** an option is in `defaults` and in `flow_defaults.vpr_options`
- **THEN** `check` fails and names the option

#### Scenario: Option that the build does not have
- **WHEN** an entry or a name of `allowed` names an option that no option of the build has
- **THEN** it is told and the package is still used

#### Scenario: Entry for an option that the device gives
- **WHEN** `read_only` has an entry for `router.route_chan_width`
- **THEN** it is told and has no effect, since `device.channel_width` already fixes it

### Requirement: R-14c Bitstream flow defaults
`flow_defaults.bitstream` SHALL say how the bitstream of the device is made in a session: `link_options` and `fabric_options` (flags of `link_openfpga_arch` and `build_fabric`, `--` and a name, no value) and `fixups` (`check_netlist_naming_conflict`, `pb_pin_fixup`, `lut_truth_table_fixup`). Anything else MUST make the package unusable. `device.bitstream` (true or false, true when missing) SHALL say whether the device can make one. See openspec/specs/bitstream/spec.md B-10 and B-11.

#### Scenario: Unknown entry
- **WHEN** `flow_defaults.bitstream` holds an entry other than `link_options`, `fabric_options` and `fixups`
- **THEN** the package is unusable

#### Scenario: device.bitstream missing
- **WHEN** `device.bitstream` is missing
- **THEN** it is taken as true

### Requirement: R-14d Yosys flow defaults
`flow_defaults.yosys_options` MAY give options of the synthesis of the device, as two lists of texts: `read_verilog` (options of the `read_verilog` of the script, each `-` and 1 to 20 letters) and `dsp_map` (parameters of the DSP mapping, each `-D <name>=<value>`). They go into the synthesis script of the package as `${READ_VERILOG_OPTIONS}` and `${YOSYS_DSP_MAP_PARAMETERS}`. A value of another form, or `yosys_options` that is not an object of lists, MUST refuse the synthesis with the name of the package. A design gives no such option (`openspec/specs/design-directory/spec.md` R-11).

#### Scenario: Option of another form
- **WHEN** `flow_defaults.yosys_options.read_verilog` has a text that is not `-` and letters
- **THEN** the synthesis for the package is refused, and the message names the package

### Requirement: R-15 Reference bitstream
A reference bitstream, when present, SHALL be for the reference design in `reference/` and the manifest SHALL record the design and the SHA-256 of the files, so the package can be tested (R-43). `reference.expected.bitstreams.build_bitstream` SHALL be the SHA-256 of the file that `build_bitstream` writes for the reference design in a session (synthesized with the package's script, then pack, place, route; openspec/specs/bitstream/spec.md).

#### Scenario: Reference bitstream recorded
- **WHEN** a package has a reference bitstream
- **THEN** the manifest records the design and the SHA-256 of the files
- **AND** `reference.expected.bitstreams.build_bitstream` is the SHA-256 of the file `build_bitstream` writes for the reference design

### Requirement: R-16 Corner files location
Files that depend on a design corner SHALL be in `corners/<corner_name>/`, not in `arch/` or `synthesis/`. Files that do not depend on a corner (the netlist structure, the bitstream, the techlib) SHALL NOT be repeated in a corner directory.

#### Scenario: Corner file in arch
- **WHEN** a corner-dependent file is placed in `arch/`
- **THEN** it does not meet this requirement

### Requirement: R-17 Corner names
A corner name SHALL match `[a-z][a-z0-9_]*`, be unique in the package, and equal its directory name. It SHALL be listed in `corners.list` with `process`, `voltage` (V), `temperature` (degrees C) and `rc`, the RC extraction corner (for example `typ`, `cworst`, `cbest`, `rcworst`, `rcbest`). Two corners MAY differ in `rc` only.

#### Scenario: Corner with no rc
- **WHEN** a corner in `corners.list` has no `rc`
- **THEN** `check` fails with a message that names the problem

#### Scenario: Corner name and directory differ
- **WHEN** a corner file's `corner` field and its directory differ
- **THEN** `check` fails

### Requirement: R-18 Default corner
When a package has corners, `corners.default` SHALL name one of them. The flow SHALL use the default corner when the user gives none. A package with no `corners` field has no corners; its `arch/vpr_arch.xml` then has no timing variables and is used as it is.

#### Scenario: Default not in list
- **WHEN** `corners.default` is not in `corners.list`
- **THEN** `check` fails

#### Scenario: Run with no corner
- **WHEN** a run gives no corner
- **THEN** it uses `corners.default`

#### Scenario: Package with no corners
- **WHEN** a package has no `corners` field
- **THEN** `arch/vpr_arch.xml` is used as it is

### Requirement: R-19 Corner-dependent files
A file with a corner-dependent type SHALL carry a `corner` field in `files`, and its path SHALL be inside that corner's directory. The `timing_data` file (`timing_data.json`) of a corner SHALL hold the values for that corner (R-22).

#### Scenario: Corner file outside its directory
- **WHEN** a corner-dependent file has a `corner` field but its path is outside that corner's directory
- **THEN** `check` fails

### Requirement: R-20 Types
The manifest SHALL use only the types of the table below. A package MAY add types that start with `x_`; tools SHALL ignore them, and `check` SHALL apply to their files the rules of every file (R-5, R-6, R-30). For example, the packages of the repository list the OpenFPGA script of their reference flow as `{ "type": "x_openfpga_script", "path": "reference/flow.openfpga" }` and the cells that their OpenFPGA architecture refers to as `x_cell_library`.

| Type | File | Required when |
|------|------|---------------|
| `vpr_arch` | VPR architecture XML | always |
| `openfpga_arch` | OpenFPGA architecture XML | always |
| `bitstream_setting` | bitstream settings XML | no |
| `simulation_setting` | simulation settings XML | testbench generation |
| `repack_constraints` | repack design constraints | the arch needs them |
| `pin_constraints` | pin constraints | the arch needs them |
| `pcf_config` | custom PCF commands (R-29) | optional |
| `fabric_key` | fabric key | fabric uses a key |
| `tile_config` | tile config | tile-based fabric |
| `io_info` | I/O naming and location table | no |
| `io_map` | I/O map (R-25) | optional |
| `wdc_defaults` | default constraints in WDC (R-26) | optional |
| `yosys_script` | Yosys script | synthesis support |
| `yosys_cell_sim` | cell simulation models | synthesis support |
| `yosys_adder_map` | techmap of the adders (carry chains) | the device has carry chains |
| `yosys_dsp_map` | techmap of the DSP blocks | the device has DSP blocks |
| `yosys_ff_map` | techmap of the flip-flops | the device has flip-flops that Yosys does not map |
| `yosys_bram_map` | techmap of the memory blocks | the device has BRAM |
| `yosys_map` | another techmap file, read by the script | per architecture |
| `yosys_bram_rules` | memory inference rules | the device has BRAM |
| `sdc` | default timing constraints | optional |
| `timing_data` | values of the `vpr_arch` timing variables for one corner (has `corner`) | `vpr_arch` has variables |
| `rr_graph` | routing resource graph of one corner (has `corner`, R-27) | optional |
| `router_lookahead` | router lookahead of one corner (has `corner`, R-27) | optional |
| `place_delay_lookup` | placement delay lookup of one corner (has `corner`, R-27) | optional |
| `timing_lib` | Liberty timing data of one corner (has `corner`), stored and checked only | optional |
| `timing_sdf` | SDF delays of one corner (has `corner`), stored and checked only | optional |
| `timing_table` | other delay tables of one corner (has `corner`), stored and checked only | optional |
| `power_data` | power data of one corner (has `corner`) | optional |
| `corner_info` | `corner.json` of one corner (has `corner`) | optional |
| `fabric_bitstream_paths` | the path of each configuration bit (R-28) | optional |
| `netlist_symbols` | the symbols of the netlist views, `views/netlist_symbols.svg` (R-52) | optional |
| `reference_design` | reference RTL | reference design |
| `crr_sb_maps` | the switch block map of a custom routing graph, YAML (R-55) | custom routing |
| `crr_sb_template` | a switch block template of a custom routing graph, CSV (R-55) | custom routing |

#### Scenario: Extension type
- **WHEN** a package lists a file of type `x_openfpga_script`
- **THEN** tools ignore it
- **AND** `check` applies the rules R-5, R-6 and R-30 to its file

#### Scenario: Unknown type
- **WHEN** a package lists a type that is neither in the table nor starts with `x_`
- **THEN** `check` fails (a manifest that still has `role` is refused with a message that names `type`)

### Requirement: R-21 Stored-only timing files
Liberty (`timing_lib`), SDF (`timing_sdf`) and other delay tables (`timing_table`) SHALL be only stored and checked for now. The checks are those of every file: listed with a type and a corner (R-19), path rules (R-5), checksum (R-30). The flow SHALL NOT read them, and `check` SHALL NOT parse their content. They are for the tools that sign off the timing of a design outside OpenFPGA; VPR and OpenFPGA use only `timing_data` (R-22).

#### Scenario: Changed .lib file
- **WHEN** a `.lib` file has a changed checksum
- **THEN** `check` fails

#### Scenario: Content not parsed
- **WHEN** a `.lib` file has content that is not valid Liberty but a correct checksum
- **THEN** `check` does not fail on its content

### Requirement: R-22 Timing variables
`arch/vpr_arch.xml` SHALL hold a variable of the form `${name}` in place of each timing value (delays, capacitances, resistances) that depends on the corner. `timing_data.json` of a corner SHALL map each variable name to its value for that corner. The tool SHALL replace the variables in memory when it reads the architecture for the selected corner. The file in the package MUST NOT be changed and no annotated copy SHALL be written into the package (R-32); the copy for a run is a temporary file outside the package, deleted when the process ends. Only the values change: the grid, routing and blocks are the same for all corners. The template has no default values, so it is not valid VPR input until the variables are replaced; a tool that does not know packages cannot read it directly.

#### Scenario: Two corners
- **WHEN** the same package is run for corner A and for corner B
- **THEN** the architectures differ only in the timing values, equal to the values of each `timing_data.json`
- **AND** the package files have the same checksums after the run

#### Scenario: Unit-scaled packages
- **WHEN** two packages have the same timing, one in `ps` and one in `ns` with the values divided by 1000
- **THEN** they give the same architecture after substitution

### Requirement: R-23 Variable checks
`check` SHALL fail when a variable in `vpr_arch.xml` has no value in the `timing_data.json` of one of the corners, and when a package with no corners has variables in `vpr_arch.xml`. It SHALL warn when a `timing_data.json` has a name that is not a variable of `vpr_arch.xml`. A flow run MUST fail with the variable name when a value is missing, and MUST NOT run with a variable left in the architecture.

#### Scenario: Value missing in a corner
- **WHEN** a variable of `vpr_arch.xml` has no value in a corner's `timing_data.json`
- **THEN** `check` fails
- **AND** a flow run with a value deleted fails with the variable name

#### Scenario: Extra name
- **WHEN** a `timing_data.json` has a name that is not a variable of `vpr_arch.xml`
- **THEN** `check` warns

### Requirement: R-24 Timing units
The manifest SHALL have `timing_units` with a unit for `time` (`ns`, `ps`, `fs`), `capacitance` (`pF`, `fF`) and `resistance` (`ohm`, `kohm`). All numbers in all `timing_data.json` files of the package SHALL be in these units. The kind of a variable comes from the end of its name: `_T` is time, `_C` is capacitance and `_R` is resistance, for example `${lut_T}`, `${wire_C}`, `${switch_R}`. `timing_data.json` SHALL be a flat map from the name without `${}` to a number, for example `{"lut_T": 120, "wire_C": 3.5}`. The tool SHALL convert each value to the unit VPR reads (seconds, farads, ohms) when it replaces the variable. `check` MUST fail when `timing_units` is missing in a package with `timing_data` files, when a unit is not in the lists, when a variable name does not end in `_T`, `_C` or `_R`, and when a value is not a number.

#### Scenario: Missing or unknown unit
- **WHEN** `timing_units` is missing, or has a unit not in the lists
- **THEN** `check` fails

#### Scenario: Variable without suffix
- **WHEN** a variable name has no `_T`, `_C` or `_R` suffix
- **THEN** `check` fails

#### Scenario: Conversion
- **WHEN** `${lut_T}` is replaced and `timing_units.time` is `ps` with `"lut_T": 120`
- **THEN** the value given to VPR is 120 ps converted to seconds

### Requirement: R-25 I/O map
The I/O map (type `io_map`) SHALL be a CSV file, comma- or tab-separated, with a header row that names all of these columns, in any order. A missing column, or a column of another name, MUST be an error. There SHOULD be one row per I/O subtile of the layout, and one per global port of the fabric; a subtile with no row is allowed (see below).

| Column | Meaning |
|--------|---------|
| `side` | `TOP`, `BOTTOM`, `LEFT`, `RIGHT` of the I/O ring, `CORE` for an I/O inside the grid, empty for a global port. It is the name that the maker gives, not checked against the grid: the pin tables of OpenFPGA call the row `y = 0` `TOP`, which is the bottom of the grid of VPR. `write_io_map` writes the side of the grid of VPR |
| `pin_direction` | `input`, `output` or `inout` |
| `pin_type` | `GPIO`, `CONTROL`, `SCAN` or `UNDEF` |
| `row` | the `y` of the VPR grid, `(0,0)` at the bottom left |
| `col` | the `x` of the VPR grid |
| `subtile` | the subtile of the I/O in its tile |
| `netlist_name` | the name of the pin in the fabric: a port of `fpga_top` (`gfpga_pad_GPIO_PAD[3]`, `clk[0]`) |
| `customer_pin_alias` | the value is optional (the column is not): the name that a user of the device knows the pin by (a ball of the package, `LED0`) |

The rules, which `check` applies with the line of each problem:
- `row`, `col` and `subtile` name an I/O subtile of the layout. A location has one row for each pin of the fabric there (the input and the output of a pad are two pins, with two `netlist_name`).
- A global port of the fabric (a clock or a reset) has no tile: its row leaves `row`, `col` and `subtile` empty, and its `pin_type` is `CONTROL`.
- `netlist_name`, when it is given, is unique. `customer_pin_alias`, when it is given, is unique among the rows of one `pin_direction`: the input and the output of one pad may share it (`pad_fpga_io[0]` for `gfpga_pad_IO_A2F[0]` and `gfpga_pad_IO_F2A[0]`).
- An I/O subtile of the layout with no row cannot be given by `PACKAGE_PIN`, but `LOC` still places a port on it.

WDC places a port on a pin of the I/O map by `PACKAGE_PIN` (openspec/specs/wdc/spec.md R-32). The pin table, the I/O location map and the PCF of the older commands can be written from the I/O map.

#### Scenario: Valid map
- **WHEN** an I/O map with the listed columns is checked, including a tab-separated file and a global port with no location
- **THEN** `check` passes

#### Scenario: Invalid rows
- **WHEN** an I/O map has an unknown column, a location outside the grid or not an I/O subtile, a location given twice, a duplicate alias, or a bad `pin_type`
- **THEN** `check` fails with the line of each problem

#### Scenario: Input and output share an alias
- **WHEN** the input and the output of one pad share a `customer_pin_alias`
- **THEN** it is accepted, as they differ in `pin_direction`

### Requirement: R-26 WDC defaults
A package MAY have a WDC file of type `wdc_defaults`, which SHALL be read before the WDC file of the user (openspec/specs/wdc/spec.md R-46), for example the clock pins of the device.

#### Scenario: Defaults read first
- **WHEN** a session reads a package with a `wdc_defaults` file and the user gives a WDC file
- **THEN** the `wdc_defaults` file is read before the WDC file of the user

### Requirement: R-27 Cached files
A package MAY hold the files that VPR otherwise computes each time it makes the device, to save that time: the routing resource graph (type `rr_graph`), the router lookahead (`router_lookahead`) and the placement delay lookup (`place_delay_lookup`, only when the placer of the package stores one: VPR's `simple` delay model, the default, does not). In a package with corners each SHALL have a `corner` (R-19) and be in that corner's directory, as its delays are those of the corner; in a package without corners they SHALL be in `cache/`, with no corner. There SHALL be at most one of each type for a corner. A session that uses the package SHALL give the ones of its corner to VPR (`--read_rr_graph`, `--read_router_lookahead`, `--read_placement_delay_lookup`), unless `read_device_package` is given `--no_cache`. The routing resource graph SHALL be made at `device.channel_width` (R-14). The manifest SHALL record `cache.vtr_version`, the version of VTR that wrote them, as their binary formats change between versions, and `cache.key`, the SHA-256 of the files they were made from (the VPR architecture, the `timing_data` of every corner and the channel width). The key SHALL be the SHA-256, in lowercase hexadecimal, of this text, each line ending with a newline: `channel_width=<device.channel_width>`; `vpr_arch=<SHA-256 of the VPR architecture>`; `timing_data.<corner>=<SHA-256 of its file>` for each corner, by the name of the corner in byte order; and, in a package with a custom routing graph (R-55), `<type>.<path>=<SHA-256 of the file>` for each `crr_sb_maps` and `crr_sb_template` file, in the order of `files`. The hash of a file is of its bytes, in lowercase hexadecimal. The cached files MAY be compressed (`.gz`, as `rr_graph.bin.gz`): the checksums and the key are those of the file as it is in the package, and a session unpacks it into a folder of its own, never into the package, before it gives it to VPR; a file that cannot be unpacked refuses the package at `read_device_package`. A package with cached files and no `cache.vtr_version` or `cache.key` MUST NOT load. A session whose VTR is of another version, or whose files give another key, SHALL NOT read them and SHALL let VPR make them, with a warning that says why. `report_device_package` SHALL answer `cache`: the files, whether they are read, and why not. `scripts/weft_package.py cache <pkg>` (R-49) writes them. Reading an architecture by hand forgets the package, and the options that read its cached files go back to their default.

#### Scenario: Cache used
- **WHEN** a package with cached files for the corner is read without `--no_cache`
- **THEN** the files are given to VPR with `--read_rr_graph`, `--read_router_lookahead` and `--read_placement_delay_lookup`
- **AND** packing, placement, routing and bitstream are the same as without them or with `--no_cache`

#### Scenario: Stale cache
- **WHEN** `cache.vtr_version` differs from the installed VTR, or the channel width gives another key
- **THEN** the files are not read and a warning says why

#### Scenario: Missing cache fields
- **WHEN** a package has cached files and no `cache.vtr_version` or `cache.key`
- **THEN** it does not load

#### Scenario: Architecture read by hand
- **WHEN** an architecture is read by hand after a package
- **THEN** the options that read cached files return to their default

### Requirement: R-28 Fabric bitstream paths
A package for a device with bitstream support MAY hold the paths of the configuration bits of its fabric (type `fabric_bitstream_paths`, in `bitstream/`), written once by `write_fabric_bitstream --path_only`: they are the same for every design. The bitstream of a design is then written with `--value_only`, which is small, and the two together give the full bitstream. The architecture bitstream (`build_architecture_bitstream --write_file`) SHALL NOT be part of a package: it is large and is for debugging the architecture, not for the user of the device. (Accepted and checked, but the flow does not make or use the paths yet.)

#### Scenario: Value-only bitstream
- **WHEN** the bitstream of the reference design is written with `--value_only` using the `fabric_bitstream_paths` of the package
- **THEN** the two together equal the full bitstream

### Requirement: R-29 Custom PCF commands
A package MAY hold the custom PCF commands of the device (type `pcf_config`, the file format of `pcf2place --pcf_config`), which a session SHALL give to `pcf2place` when the pin constraints of the user are a PCF file. (Accepted and checked, but the flow does not use it yet.)

#### Scenario: PCF pin constraints
- **WHEN** the pin constraints of the user are a PCF file and the package has a `pcf_config`
- **THEN** the session gives the `pcf_config` file to `pcf2place`

### Requirement: R-30 Checksums
`CHECKSUMS.sha256` SHALL list every file. `check` MUST fail when a file is missing, extra or changed. The checksum is SHA-256 of the bytes of the file, and no other algorithm: a line is `<64 lowercase hexadecimal digits>  <path>`, as `sha256sum` writes it, and every line SHALL have that form: an empty line, a line that starts with `#` and the binary mode of `sha256sum` (`<digits> *<path>`) MUST fail, unlike in a design directory (design-directory R-27). A line may end with a carriage return. The hash is of all the bytes: nothing is left out of it (the date comments of a bitstream are left out only when a bitstream is compared with a reference, R-43).

#### Scenario: Changed file
- **WHEN** a file of the package has changed since the checksums were written
- **THEN** `check` fails with a message that names the problem

#### Scenario: Comment line changed
- **WHEN** only a `//` comment line that holds a date differs in a bitstream file of the package
- **THEN** the hash differs and `check` fails

### Requirement: R-31 Version range
`check` and `read_device_package` SHALL fail when the installed OpenFPGA or VTR version is outside the range in the manifest: `openfpga.min_version`, `openfpga.max_version`, `vtr.min_version` and `vtr.max_version`, each a version like `1.3.17` (or `1.3`, or `1`) or null, compared by their three numbers (what follows a `-` or `+` is ignored). A value that is not a version SHALL fail too.

#### Scenario: min_version too high
- **WHEN** `min_version` is higher than the installed OpenFPGA
- **THEN** `check` fails

### Requirement: R-32 Package is read-only
A package MUST NOT write into itself, except by `cache` (R-49). All generated files of a run SHALL go to its output directory. The output directory of a run is the current directory of the process that runs the flow (the folder of the session in the MCP server and the web app): each command writes in a folder of it that it names, `synth/` for `read_design` and `synth`, `bitstream/` for `build_bitstream` (bitstream B-20), or in the folder or file that it is given (`--output_dir`, `--file`).

#### Scenario: Read-only package directory
- **WHEN** a run is made from a read-only package directory
- **THEN** it succeeds
- **AND** all generated files are in the output directory

### Requirement: R-40 check command
`weft package check <pkg> [--no-checksums]` SHALL validate the manifest against the schema and apply the checks of the loader (those of `read_device_package`, R-46, without reading the package into a session), and exit non-zero when there is an error, with one line per problem on the standard error: `error: <message>` or `warning: <message>`. A warning (R-2, R-23) does not fail the check.

#### Scenario: Invalid package
- **WHEN** `check` runs on a package with a problem
- **THEN** it exits non-zero with one line per problem

### Requirement: R-43 test command
`weft package test <pkg>` SHALL check the package, then run the reference design in `reference/` through the flow (a Verilog design is synthesized with the script of the package; then pack, place, route, analysis and `build_bitstream`, in a folder of its own that is removed) and compare the results with those recorded in `reference.expected`, one line each (`ok: <name>` on the standard output, `error: <name>: expected X, got Y` on the error output), and SHALL exit non-zero when one differs, when the package records no results, or when the flow fails. A bitstream other than the one of `build_bitstream` is not made by the test and gives a warning. It compares: the critical path delay, the Fmax, the wirelength, the channel width and the blocks of each type, as VPR logs them, and the SHA-256 of each bitstream file without its `//` comment lines, which hold the date of the run.

#### Scenario: Test on a package with a reference
- **WHEN** `test` is run on a package that has a reference design and recorded results
- **THEN** the results match the recorded ones

### Requirement: R-45 Python Session
The Python `Session` (`weft.session.Session`) SHALL have `read_device_package(<path>, corner=<name>, cache=True)`, which runs `read_device_package` (R-46) and so reads the VPR architecture and the OpenFPGA architecture from the package, and `device_package()`, which gives the answer of `report_device_package` (R-51) with the files of the package, or nothing when the architectures were not read from a package. `corner` SHALL default to `corners.default` (R-18).

#### Scenario: Same device as manual reads
- **WHEN** `Session(device_package=...)` is made
- **THEN** it gives the same device as `read_vpr_arch` and `read_openfpga_arch` on the same files

#### Scenario: Corner selection
- **WHEN** runs are made with `corner=A`, `corner=B` and no corner
- **THEN** each of the first two reads the files of its own corner
- **AND** the third uses `corners.default`

### Requirement: R-46 read_device_package
The shell SHALL have `read_device_package --file <dir> [--corner <name>] [--no_cache]`, in C++, which the Python `Session`, the MCP server and the web app call. It MUST be refused when `check` would fail, or when the corner is not in the package. It SHALL:
- check the manifest and the files (R-2 to R-7, R-9, R-10, R-14 to R-14e, R-17 to R-20, R-22 to R-25, R-27, R-30 and R-52, as far as the Status says they are implemented);
- set the options of `flow_defaults.vpr_options` (R-14b), the `defaults` and the `value` of the `read_only` and `hidden` entries of `flow_defaults.app_options` (R-14e), `router.route_chan_width` to `device.channel_width`, which is then read only (R-14), and the options that read the cached files of the corner (R-27); and keep the read only and hidden options of the package (or the options that `allowed` does not list), with their reasons, for the session; and be refused when `hidden` and `allowed` are both defined;
- read the VPR architecture with the layout `device.layout`, then the OpenFPGA architecture: the device is made once, with the channel width and the cached files;
- keep for the session what the flow needs later: the Yosys script and its techlib files, the I/O map, and the `wdc_defaults`, which it reads;
- read the files of the types `simulation_setting` and `bitstream_setting`, and keep `flow_defaults.bitstream` and `device.bitstream` for `build_bitstream` (openspec/specs/bitstream/spec.md B-3).

The package is an input of the session: a checkpoint saves it, the journal has the command, and a replay runs it.

#### Scenario: Same session as the Python reading
- **WHEN** `read_device_package` is run
- **THEN** it gives the session of the Python reading: the same architectures, layout, channel width and options set or not set, and the refusals with the same reasons

#### Scenario: Unknown corner
- **WHEN** `--corner` names a corner that is not in the package
- **THEN** the command is refused

#### Scenario: Checkpoint and replay
- **WHEN** a checkpoint is restored or the journal is replayed
- **THEN** the package is restored and read again

#### Scenario: Rules kept
- **WHEN** a session is restored from a checkpoint or a journal is replayed
- **THEN** the read only and hidden options of the package are fixed and refused as before

### Requirement: R-47 Corner directories
`check` SHALL verify that every corner in `corners.list` has a directory `corners/<name>` and every corner directory is listed.

#### Scenario: Directory not in list
- **WHEN** a corner directory is not in `corners.list`
- **THEN** `check` fails with a message that names the problem

#### Scenario: Listed corner without directory
- **WHEN** a corner in `corners.list` has no directory
- **THEN** `check` fails

### Requirement: R-48 write_io_map
`write_io_map --file <f.csv>` SHALL write a first I/O map for the device of the session: a row for each I/O subtile of the grid with `side`, `row`, `col` and `subtile`, and `netlist_name` once the fabric is built. The maker of the package fills in `pin_type`, `pin_direction` and `customer_pin_alias`.

#### Scenario: Written map passes check
- **WHEN** `write_io_map` writes a map
- **THEN** the map passes `check`

#### Scenario: Equivalence with pin table
- **WHEN** the CSV is made from the pin table and the I/O location map of basic_tests/io_constraints/example_pcf
- **THEN** it places the pins of its PCF as `pcf2place` does

### Requirement: R-49 cache command
`scripts/weft_package.py cache <pkg> [--corner <name> ...]` SHALL make the device of each corner (by routing a design of one LUT, which needs no synthesis) and write its files of R-27 into the package, then update the manifest (`cache.vtr_version`, `cache.key`) and the checksums. `scripts/weft_package.py checksums <pkg>` SHALL write `CHECKSUMS.sha256` again. They are the only commands that write into a package after `create`. Later, it also writes the `fabric_bitstream_paths` of R-28.

#### Scenario: Cache written
- **WHEN** `cache` is run on a package
- **THEN** the files of R-27 are written for each corner
- **AND** `cache.vtr_version`, `cache.key` and the checksums are updated

### Requirement: R-50 info --json
`weft package info <pkg> --json` SHALL print what `report_device_package --file` answers (R-51): the package with its directory, its files and its flow defaults, in the envelope `{schema_version, kind: "device_package", stage, data}` used by the other JSON queries, with the schema `schemas/device_package.schema.json`. Without `--json` it prints a few lines for a person. A package with an error is not described: its problems are printed and the exit is non-zero.

#### Scenario: Output validates
- **WHEN** `info --json` is run
- **THEN** the output validates against its schema

### Requirement: R-51 report_device_package
`report_device_package` SHALL answer, as JSON (kind `device_package`), the package of the session: its name, version, device, files, flow defaults and what `read_device_package` set or did not set, and why. With `--file <dir>` (`-f`) it SHALL check and describe the package of that directory without reading it into the session, and fail when the package would be refused; `--no_checksums` leaves out the check of the checksums. This is the check of a package until the `check` command of R-40 exists.

#### Scenario: Check a package without reading it
- **WHEN** `report_device_package --file <dir>` is run on a package with a changed file
- **THEN** the command fails and names the file, and the session is unchanged

#### Scenario: Answer validates
- **WHEN** `report_device_package` is run
- **THEN** the answer validates against its schema

### Requirement: R-52 Netlist symbols
A package MAY hold the symbols of the netlist views of the web app (type `netlist_symbols`, the file `views/netlist_symbols.svg`, at most one): an SVG file in the subset of docs/design/app/plan_netlist_symbols.md (section 2). Its symbols SHALL replace the default symbols of the same `s:type`, hide them (`s:hide="true"`) or add new ones, and its `s:color` SHALL give the light and dark colours of its roles. Reading the package MUST refuse a file outside the subset (scripts, styles, images, links, events, colours on shapes, transforms other than translate and scale), a role with no colours or without both a light and a dark one, a symbol with no alias that is not hidden, a hidden symbol that draws something, and layout options other than `layerSpacing`, `nodeSpacing` and `direction`. An element marked `s:preview="true"` is for a picture of the file only: it SHALL be skipped, and a port MAY hold it. A hidden symbol that is not a default symbol MUST be refused by the app, which then uses the default symbols and says why.

#### Scenario: File outside the subset
- **WHEN** the SVG holds a script
- **THEN** reading the package refuses it

#### Scenario: Role without both colours
- **WHEN** a role has no light or no dark colour
- **THEN** reading the package refuses it

#### Scenario: Hidden non-default symbol
- **WHEN** the file hides a symbol that is not a default symbol
- **THEN** the app refuses it, uses the default symbols and says why

### Requirement: R-53 Corners of the analysis
`corners.analysis` MAY be a list of 1 or more corner names of `corners.list`, with no repeat: the value that the application option `weft.analysis_corners` has when the package is read (SE-50), and so the corners that the `analysis` stage times when it is not given `corners` (SE-47). Without it, the option lists every corner of the list. It does not change `corners.default`, the value that `weft.implementation_corner`, the corner for packing, placement and routing, has when the package is read (R-18, R-54). `check` MUST fail on a name that is not in `corners.list`, an empty list, a repeated name, and `corners.analysis` in a package with no `corners.list`. `report_device_package` and `weft package info --json` SHALL give it. `check` SHALL warn when the list leaves out `corners.default`, since the implementation corner is timed anyway.

`weft.analysis_corners` SHALL NOT be in `flow_defaults.app_options.defaults`: `check` fails, and says that `corners.analysis` gives it (as R-54 for the implementation corner).

#### Scenario: Valid list
- **WHEN** `corners.analysis` is `["ss_0p72v_125c_cworst", "ff_0p88v_m40c_cbest"]` and both are in `corners.list`
- **THEN** `check` passes and `report_device_package` gives the list

#### Scenario: Unknown name
- **WHEN** `corners.analysis` has a name that is not in `corners.list`
- **THEN** `check` fails and names it

#### Scenario: Default left out
- **WHEN** `corners.analysis` does not list `corners.default`
- **THEN** `check` warns and the package loads

#### Scenario: No corners field
- **WHEN** a package has no `corners` and defines `corners.analysis`
- **THEN** `check` fails

### Requirement: R-54 Implementation corner and the option rules
`corners.default` (R-18) SHALL be the default value of the application option `weft.implementation_corner` (SE-49). The option SHALL NOT be in `flow_defaults.app_options.defaults`, `check` MUST fail when it is (one option has one default, as for `vpr_options` in R-14b), and `corners.default` SHALL be the one way to give it. It MAY be in `read_only` (with a `value` that is a corner of the package, or without, which fixes it to `corners.default`), which fixes the corner for the device, and in `allowed` or `hidden` as any option: when it is hidden, the option is not recognised and the flow uses its `value`, as R-14e says. `check` MUST fail on a `value` of `read_only` or `hidden` that is not in `corners.list`. In a package with no `corners`, an entry for it SHALL be told and have no effect.

#### Scenario: Default in defaults
- **WHEN** `app_options.defaults` has `weft.implementation_corner`
- **THEN** `check` fails and says that `corners.default` gives it

#### Scenario: Fixed corner
- **WHEN** `read_only` has `{"name": "weft.implementation_corner", "value": "ss", "reason": "Signed off at ss"}`
- **THEN** a session uses `ss` and `set_app_option` for the option is refused with the reason

#### Scenario: Hidden corner
- **WHEN** the option is in `hidden` with `value` `ff` and `corners.default` is `ss`
- **THEN** the flow uses `ff`, as R-14e says for the value of a hidden option, and the option is not recognised

#### Scenario: Value not a corner
- **WHEN** a `read_only` entry for the option has a `value` that is not in `corners.list`
- **THEN** `check` fails

### Requirement: R-55 Custom routing graph
A package MAY give the routing graph of its device as a custom routing graph of VPR (CRR, `vtr-verilog-to-routing/doc/src/vpr/custom_rr_graph_generator.rst`): one file of the type `crr_sb_maps`, the switch block map, and the switch block templates that it names, of the type `crr_sb_template`, all in one folder. A session that reads the package SHALL set the application options `crr.sb_maps` to the map and `crr.sb_templates` to the folder of the templates, by their paths in the package, before it reads the architectures. They are options that the device gives (R-14e): read only without an entry. An entry `sb_maps` or `sb_templates` of `flow_defaults.vpr_options` SHALL be told and have no effect in such a package. The use of the package MUST stop when the build of VPR has no such options. The key of the cached files (R-27) SHALL include these files, and only in a package that has them, so that the key of another package does not change. `check` MUST fail on a map with no template, a template with no map, two maps, and templates in more than one folder. The names that the map gives are not checked: VPR refuses a template that is missing, and a file of the folder that the manifest does not list fails R-6.

#### Scenario: Options set
- **WHEN** a session reads a package with `routing/sb_maps.yml` (`crr_sb_maps`) and `routing/templates/*.csv` (`crr_sb_template`)
- **THEN** `crr.sb_maps` is the path of the map and `crr.sb_templates` the path of `routing/templates`, and both are read only

#### Scenario: Templates in two folders
- **WHEN** the templates of a package are in `routing/a/` and `routing/b/`
- **THEN** `check` fails and names both folders

#### Scenario: Map without templates
- **WHEN** a package has a file of the type `crr_sb_maps` and none of the type `crr_sb_template`
- **THEN** `check` fails

## Design Notes

- A manifest in JSON, not XML: the schemas in `schemas/` are already JSON, and it is read by Python and by C++ (nlohmann/json, for `read_device_package`).
- A table of types, not a fixed file name per type, so that two devices may name their files differently and one device may have several `yosys_map` files. The field is `type` (it was `role` in the first drafts).
- Checksums in a separate file so that a person can regenerate them with `sha256sum` and no tool.
- Code location: the C++ part is `read_device_package`, `report_device_package`, `write_io_map` and the reader of the I/O map. It is in `plugins/weft`. The part of the package tool that exists is Python, `scripts/weft_package.py`.
- Existing devices: a first set of packages is made with `create` from existing tasks, one with logic only, one with BRAM and one with DSP (`basic_tests/generate_fabric`, `fpga_verilog/bram/dpram1k` and `fpga_bitstream/extract_dsp_mode_bit`).
- The tests are `tests/plugin/test_package_*.py` and the packages of `device-packages/tests` (legacy test IDs T-1 to T-17 are folded into the scenarios above).
- Decided with the owner: one layout per package (R-7), no generated fabric netlist (R-8), license in the manifest and a `LICENSE` file (R-9), the field `type` of a file (R-20), cached routing files per corner (R-27), no architecture bitstream (R-28), Liberty and SDF only stored and checked (R-21), RC extraction corner is part of a corner (R-17), variables are `${name}` with no default values (R-22), timing units are in the manifest and the kind of a variable comes from its `_T`, `_C` or `_R` suffix (R-24).

## Open Points

Decisions for the owner, from the implementation of the review (2026-11-27):

- **D-1 A package whose `LICENSE` is a placeholder.** `check` only requires the file. A package made before R-9 may hold a `LICENSE` with no license text yet. The text has to come from the owner of the package. Open: should `check` refuse a `LICENSE` that is empty or says it is a placeholder?
- **D-2 Cached files kept as `x_` types.** A package made before R-27 may keep its routing resource graph and router lookahead as `x_` types (for example a compressed graph), next to the files that `cache` writes now. Tools ignore the `x_` copies. Open: should they be removed from such packages, or `cache` remove them?
- **D-3 No transition from `role`.** A manifest that still has `role` is refused, with a message that names `type`. Open: should the loader accept `role` for a while (R-2), or is the rename done since every known package is migrated?
- **D-4 Cached files of the packages of the repository.** They are not in the repository: they depend on the build of VTR and are large binary files. The tests make them in a copy. Open: keep it so, or add them to the repository and make them again with each update of VTR?
- **D-5 `fabric_bitstream_paths` (R-28) and `pcf_config` (R-29).** They are accepted and checked, but the flow does not make or use them yet. Open: when to implement `cache` writing the paths and `build_bitstream` writing a value-only bitstream with them, and `pcf2place` taking the custom PCF commands.
- **D-6 The placement delay lookup.** VPR's default delay model of the placer (`simple`) stores none, so `cache` writes it only for a package whose flow sets another model (`delta`, `delta_override`). Open: should a package set `delta` to profit from the cache?
