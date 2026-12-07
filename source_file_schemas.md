# Source File Schemas

This document outlines the raw column headers and fields extracted from each source file used in the Application Dependency Analysis & Decomposition Engine.

---

## 1. ARM ServiceNow File

* `Number`
* `Name`
* `Application family`
* `Description`
* `Short name`
* `Install Status`
* `Company`
* `Portfolio`
* `Business criticality`
* `Technology Recovery Time Objective (Technology RTO)`
* `Technology Recovery Point Objective (Technology RPO)`
* `Data classification`
* `ICOFR`
* `Application type`
* `Architecture type`
* `Install type`
* `Internet accessible`
* `Platform host Support group`
* `Business owner`
* `IT Application owner`
* `Application Assessor`
* `Application Architect`
* `Current Resiliency class`
* `Target resiliency class`
* `Resiliency Status`
* `DR documentation`
* `Billing code`
* `Updated`
* `Last updated by`
* `Created`
* `Created by`
* `Serial number`
* `Work notes`
* `Application category`
* `Portfolio manager`
* `Model ID`
* `Software model`
* `Technology stack`
* `Comments`
* `DNS Domain`
* `Environment`
* `OT device details`
* `Platform`
* `Publisher`
* `Business Unit`

---

## 2. Axonius Devices

* `Aggregated: Adapter Connections`
* `Aggregated: Preferred Asset Name`
* `Aggregated: Preferred Boot Time`
* `Aggregated: Preferred Cloud Provider Account Name`
* `Aggregated: Preferred Cloud Provider Account Name and Account ID`
* `Aggregated: Preferred Company`
* `Aggregated: Preferred Compliance Last Scan`
* `Aggregated: Preferred Config Item ID`
* `Aggregated: Preferred CPUs: Description`
* `Aggregated: Preferred CPUs: Manufacturer`
* `Aggregated: Preferred CPUs: Bitness`
* `Aggregated: Preferred CPUs: Family`
* `Aggregated: Preferred CPUs: Cores`
* `Aggregated: Preferred CPUs: Logical Cores`
* `Aggregated: Preferred CPUs: Threads in core`
* `Aggregated: Preferred CPUs: Load Percentage`
* `Aggregated: Preferred CPUs: Architecture`
* `Aggregated: Preferred CPUs: Clockspeed (GHZ)`
* `Aggregated: Preferred CS Sensor Update Policy: Applied`
* `Aggregated: Preferred CUs Behind Latest`
* `Aggregated: Preferred Device Manufacturer`
* `Aggregated: Preferred Device Model`
* `Aggregated: Preferred Device Type`
* `Aggregated: Preferred Domain`
* `Aggregated: Preferred Earliest First Seen`
* `Aggregated: Preferred Earliest First Seen Adapter`
* `Aggregated: Preferred Host Name`
* `Aggregated: Preferred Host Name (FQDN)`
* `Aggregated: Preferred Is Virtual`
* `Aggregated: Preferred Last Vuln Scan`
* `Aggregated: Preferred Latest Last Seen`
* `Aggregated: Preferred Latest Last Seen (agents)`
* `Aggregated: Preferred Latest Last Seen Adapter`
* `Aggregated: Preferred Location Name`
* `Aggregated: Preferred OS: Bitness`
* `Aggregated: Preferred OS: Build`
* `Aggregated: Preferred OS: Code Name`
* `Aggregated: Preferred OS: Combined OS Fields`
* `Aggregated: Preferred OS: Distribution`
* `Aggregated: Preferred OS: Distribution Name`
* `Aggregated: Preferred OS: Edition`
* `Aggregated: Preferred OS: End of Extended Support`
* `Aggregated: Preferred OS: End of Life`
* `Aggregated: Preferred OS: End of Support`
* `Aggregated: Preferred OS: Full String`
* `Aggregated: Preferred OS: Is End of Extended Support`
* `Aggregated: Preferred OS: Is End of Life`
* `Aggregated: Preferred OS: Is End of Support`
* `Aggregated: Preferred OS: Is Latest OS Version`
* `Aggregated: Preferred OS: Is Supported OS Version`
* `Aggregated: Preferred OS: Is Windows Server`
* `Aggregated: Preferred OS: Kernel Version`
* `Aggregated: Preferred OS: Latest OS Version`
* `Aggregated: Preferred OS: Major`
* `Aggregated: Preferred OS: Minor`
* `Aggregated: Preferred OS: OS Version`
* `Aggregated: Preferred OS: Patch`
* `Aggregated: Preferred OS: Type`
* `Aggregated: Preferred OS: Type and Distribution`
* `Aggregated: Preferred OS: Windows Patch Version`
* `Aggregated: Preferred OS: Windows Version`
* `Aggregated: Preferred Physical Location`
* `Aggregated: Preferred Risk Score`
* `Aggregated: Preferred Serial Number`
* `Aggregated: Preferred Serial Number (VMware formatted)`
* `Aggregated: Preferred Site Code`
* `Aggregated: Preferred Status`
* `Aggregated: Preferred Total CPU Cores`
* `Aggregated: Preferred Total Disk Space (GB)`
* `Aggregated: Preferred Total Partitions Space (GB)`
* `Aggregated: Preferred Total Physical Processors`
* `Aggregated: Preferred Total RAM (GB)`
* `Aggregated: Preferred Uptime`
* `Aggregated: Preferred User`
* `Aggregated: Preferred User Manager`

*(Note: Duplicate CPU entries in the raw export list have been deduplicated for clarity.)*

---

## 3. BA-AS-A-SERVER (`BA_AS_Server_No_Filter==DO_NOT_RUN==.csv`)

### Business Application Fields
* `u_business_application_1`
* `u_business_application_1.number`
* `u_business_application_1.serial_number`
* `u_business_application_1.portfolio`
* `u_business_application_1.u_icofr`
* `u_business_application_1.data_classification`
* `u_business_application_1.u_recovery_time_objective_rto`
* `u_business_application_1.u_recovery_point_objective_rpo`
* `u_business_application_1.application_type`
* `u_business_application_1.architecture_type`
* `u_business_application_1.install_type`
* `u_business_application_1.u_internet_accessible`
* `u_business_application_1.gl_account`
* `u_business_application_1.operational_status`
* `u_business_application_1.install_status`
* `u_business_application_1.it_application_owner`
* `u_business_application_1.support_group`
* `u_business_application_1.u_application_assessor`
* `u_business_application_1.u_current_resiliency_class`
* `u_business_application_1.u_resiliency_status`
* `u_business_application_1.u_target_resiliency_class`
* `u_business_application_1.short_description`
* `u_business_application_1.category`
* `u_business_application_1.subcategory`
* `u_business_application_1.application_category`
* `u_business_application_1.sys_class_name`

### Application Service & Relationship Fields
* `u_rel_business_application_1_service_1.type`
* `u_service_1`
* `u_service_1.number`
* `u_service_1.serial_number`
* `u_service_1.service_classification`
* `u_service_1.sys_class_name`

### Server & Relationship Fields
* `u_rel_service_1_server_1.type`
* `u_server_1`
* `u_server_1.serial_number`
* `u_server_1.virtual`
* `u_server_1.hardware_status`
* `u_server_1.hardware_substatus`
* `u_server_1.last_discovered`
* `u_server_1.fqdn`
* `u_server_1.environment`
* `u_server_1.location`
* `u_server_1.support_group`
* `u_server_1.ip_address`
* `u_server_1.ram`
* `u_server_1.os`
* `u_server_1.os_version`
* `u_server_1.os_service_pack`
* `u_server_1.sys_class_name`

---

## 4. CMDB-CI-SERVER (`cmdb_ci_server.csv`)

* `name`
* `sys_created_on`
* `install_status`
* `ip_address`
* `location`
* `fqdn`
* `manufacturer`
* `model_id`
* `os`
* `os_version`
* `short_description`
* `sys_class_name`
* `operational_status`
* `owned_by`
* `cpu_core_count`
* `chassis_type`
* `ram`
* `internet_facing`
* `disk_space`
* `change_control`
* `asset`
* `asset_tag`
* `attributes`
* `u_bmc_cpu_core_count`
* `u_bmc_cpu_count`
* `business_unit`
* `cd_rom`
* `cd_speed`
* `cpu_core_thread`
* `cpu_count`
* `cpu_manufacturer`
* `cpu_name`
* `cpu_speed`
* `cpu_type`
* `can_print`
* `category`
* `classification`
* `cluster_id`
* `cluster_name`
* `comments`
* `company`
* `correlation_id`
* `cost`
* `cost_center`
* `cost_cc`
* `sys_created_by`
* `dns_domain`
* `default_gateway`
* `department`
* `dr_backup`
* `discovery_source`
* `sys_domain`
* `sys_domain_path`
* `due`
* `due_in`
* `duplicate_of`
* `environment`
* `fault_count`
* `firewall_status`
* `first_discovered`
* `floppy`
* `form_factor`
* `frame_identification_code`
* `gl_account`
* `hardware_status`
* `host_name`
* `install_date`
* `invoice_number`
* `virtual`
* `justification`
* `u_last_logged_on_user`
* `lease_id`
* `life_cycle_stage`
* `life_cycle_stage_status`
* `mac_address`
* `maintenance_schedule`
* `managed_by_group`
* `managed_by`
* `model_number`
* `monitor`
* `most_frequent_user`
* `os_address_width`
* `os_domain`
* `os_install`
* `os_service_pack`
* `cmdb_ot_entity`
* `object_id`
* `delivery_date`
* `order_date`
* `po_number`
* `processor_name`
* `product_instance_id`
* `purchase_date`
* `unverified`
* `schedule`
* `serial_number`
* `service_tag`
* `skip_sync`
* `start_date`
* `subcategory`
* `hardware_substatus`
* `support_group`
* `supported_by`
* `sys_class_path`
* `x_avne2_addm_to_sn_td_key`
* `sys_tags`
* `sys_updated_on`
* `sys_updated_by`
* `sys_mod_count`
* `used_for`
* `vendor`
* `cmdb_ci_vm_object`
* `warranty_expiration`

---

## 5. VISUAL-GROUP (`VISUAL-GROUP.csv`)

* `CLASS`
* `OID`
* `POID`
* `META_Ref`
* `Latest_Ref`
* `Older_Ref`
* `Parents_Ref_List`
* `Contains_Ref_List`
* `Dependencies_Ref_List`
* `Hostname`
* `Details`
* `Filters`
* `DisplayName`
* `Name`
* `Environment`
* `Out of scope`
* `Description`
* `Contains`
* `Display as icon`
* `Icon`
* `Business Criticality`
* `Portfolio`
* `DNS Domain`
* `Number`
* `Architecture Type`
* `IT Application owner`
* `Resiliency Class`

---

## 6. RV_TOOLS (RVTools Exports)

* `VM`
* `Powerstate`
* `Template`
* `SRM Placeholder`
* `Config status`
* `DNS Name`
* `Connection state`
* `Guest state`
* `Heartbeat`
* `Consolidation Needed`
* `PowerOn`
* `Suspended To Memory`
* `Suspend time`
* `Suspend Interval`
* `Creation date`
* `Change Version`
* `CPUs`
* `Overall Cpu Readiness`
* `Memory`
* `Active Memory`
* `NICs`
* `Disks`
* `Total disk capacity MiB`
* `Fixed Passthru`
* `HotPlug`
* `min Required EVC Mode Key`
* `Latency Sensitivity`
* `Op Notification Timeout`
* `EnableUUID`
* `CBT`
* `Primary IP Address`
* `Network #1`
* `Network #2`
* `Network #3`
* `Network #4`
* `Network #5`
* `Network #6`
* `Network #7`
* `Network #8`
* `Num Monitors`
* `Video Ram KiB`
* `Resource pool`
* `Folder ID`
* `Folder`
* `vApp`
* `DAS protection`
* `FT State`
* `FT Role`
* `FT Latency`
* `FT Bandwidth`
* `FT Sec. Latency`
* `Vm Failover In Progress`
* `Provisioned MiB`
* `In Use MiB`
* `Unshared MiB`
* `HA Restart Priority`
* `HA Isolation Response`
* `HA VM Monitoring`
* `Cluster rule(s)`
* `Cluster rule name(s)`
* `Boot Required`
* `Boot delay`
* `Boot retry delay`
* `Boot retry enabled`
* `Boot BIOS setup`
* `Reboot PowerOff`
* `EFI Secure boot`
* `Firmware`
* `HW version`
* `HW upgrade status`
* `HW upgrade policy`
* `HW target`
* `Path`
* `Log directory`
* `Snapshot directory`
* `Suspend directory`
* `Annotation`
* `Build CRQ`
* `CreatedBy`
* `CreatedOn`
* `Decom CRQ`
* `Dell EMC vProxy Cleanup Descriptor`
* `Dell EMC vProxy FLR Session`
* `Dell EMC vProxy Session`
* `EMC vProxy Cleanup Descriptor`
* `EMC vProxy FLR Session`
* `EMC vProxy Session`
* `Last EMC vProxy Backup`
* `SRM-com.vmware.vcDr:::protected`
* `WORKGROUP`
* `XdConfig`
* `Datacenter`
* `Cluster`
* `Host`
* `OS according to the configuration file`
* `OS according to the VMware Tools`
* `Customization Info`
* `Guest Detailed Data`
* `VM ID`
* `SMBIOS UUID`
* `VM UUID`
* `VI SDK Server type`
* `VI SDK API Version`
* `VI SDK Server`
* `VI SDK UUID`