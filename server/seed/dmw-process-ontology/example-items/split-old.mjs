// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "01a257cc-b63f-7335-bd94-309848737035"
// name = "split_old"
// description = "Split the pages of a scanned letter book at its page breaks."
// runtime = "node"
// model_use = "none"
//
// [inputs.scan]
// label = "Scan"
// accepts = ["text_units"]
// required = true
// description = "The pages of the scanned letter book."
//
// [outputs.letters]
// label = "Letters"
// kind = "text_units"
// description = "One text unit per page."
//
// [limits]
// timeout_seconds = 60
// memory_megabytes = 256
// output_megabytes = 16
//
// [lifecycle]
// state = "deprecated"
// reason = "Splits letters at page breaks."
// replaced_by = "01a257cc-b63f-7335-bd94-30970a21cc6f"
// ///

// A fictional tool, replaced by split_letters.
