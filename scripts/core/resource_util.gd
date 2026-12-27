class_name ResourceUtil

const ATLAS_DIR := "res://assets/atlas/"

static func load_project_texture(path: String) -> Texture2D:
	var full_resouce_name = ATLAS_DIR + path
	if not ResourceLoader.exists(full_resouce_name):
		return null
	var res := ResourceLoader.load(full_resouce_name)
	return res as Texture2D
