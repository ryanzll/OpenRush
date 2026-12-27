# Called when the node enters the scene tree for the first time.
class_name JsonFileUtil

static func save(file_path: String, content:String) -> bool:
	var file := FileAccess.open(file_path, FileAccess.WRITE)
	if file == null:
		return false
	
	file.store_string(content)
	file.close()
	return true
	
static func load(file_path:String) -> String:
	var file := FileAccess.open(file_path, FileAccess.READ)
	if file == null:
		return ""
	
	var content := file.get_as_text()
	file.close()
	return content
