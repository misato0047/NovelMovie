@tool
extends VBoxContainer
## エディタ右側の「NovelMovie」パネル
## 台本を選んで、プレビューと動画の書き出しをボタンだけで行う

const RUN_CFG := "res://.run_settings.cfg"       # ゲーム側が読む再生設定（台本・文字なし）
const OVERRIDE := "res://override.cfg"            # 縦長のときだけ置く画面サイズの上書き
const VERTICAL_CFG := "res://formats/vertical.cfg"
const MOVIE_KEY := "editor/movie_writer/movie_file"

var scen: OptionButton
var chk_h: CheckBox
var chk_v: CheckBox
var chk_nt: CheckBox
var buttons: Array = []
var status: Label

# 絵づくり（ComfyUI）
const PIPE_SCRIPT := "res://tools/comfy/pipeline.py"
const PIPE_CONFIG := "res://tools/comfy/pipeline_okaasan.json"
const PIPE_SETTINGS := "res://tools/comfy/pipeline_settings.cfg"
var pipe_pid := -1
var pipe_status: Label
var pipe_buttons: Array = []
var pipe_poll := 0.0
var src_scene: OptionButton
var src_label: Label
var gallery: AcceptDialog
var gallery_grid: GridContainer
var gallery_info: Label
var gallery_queue: Array = []
const THUMB := Vector2i(240, 135)

var queue: Array = []
var state := "idle"            # idle / starting / playing
var wait_t := 0.0
var recording := false
var saved_movie_file := ""


func _ready() -> void:
	_build_ui()
	_refresh()


func _build_ui() -> void:
	add_theme_constant_override("separation", 8)
	var t := Label.new()
	t.text = "台本"
	add_child(t)
	var row := HBoxContainer.new()
	add_child(row)
	scen = OptionButton.new()
	scen.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(scen)
	var rb := Button.new()
	rb.text = "更新"
	rb.tooltip_text = "scenario フォルダの台本を読み直す"
	rb.pressed.connect(_refresh)
	row.add_child(rb)

	add_child(HSeparator.new())
	var pt := Label.new()
	pt.text = "プレビュー（録画しない）"
	add_child(pt)
	var prow := HBoxContainer.new()
	add_child(prow)
	var ph := Button.new()
	ph.text = "▶ 横長"
	ph.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	ph.pressed.connect(func() -> void: _begin([{"fmt": "16x9", "notext": false}], false))
	prow.add_child(ph)
	var pv := Button.new()
	pv.text = "▶ 縦長"
	pv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	pv.pressed.connect(func() -> void: _begin([{"fmt": "9x16", "notext": false}], false))
	prow.add_child(pv)

	add_child(HSeparator.new())
	var rt := Label.new()
	rt.text = "動画の書き出し"
	add_child(rt)
	chk_h = CheckBox.new()
	chk_h.text = "横長 16:9"
	chk_h.button_pressed = true
	add_child(chk_h)
	chk_v = CheckBox.new()
	chk_v.text = "縦長 9:16（ショート）"
	chk_v.button_pressed = true
	add_child(chk_v)
	chk_nt = CheckBox.new()
	chk_nt.text = "文字なし版も書き出す"
	add_child(chk_nt)
	var rec := Button.new()
	rec.text = "● 書き出す"
	rec.pressed.connect(_on_record)
	add_child(rec)
	var op := Button.new()
	op.text = "書き出し先（out フォルダ）を開く"
	op.pressed.connect(_open_out)
	add_child(op)
	buttons = [rb, ph, pv, rec]

	add_child(HSeparator.new())
	var gt := Label.new()
	gt.text = "絵づくり（ComfyUI）"
	add_child(gt)
	var g1 := Button.new()
	g1.text = "絵を作る（生成 → 一覧）"
	g1.tooltip_text = "Comfy Desktop を起動しておいてください。全場面を生成して、16色の候補一覧を作ります（30分ほど）"
	g1.pressed.connect(func() -> void: _run_pipeline("run"))
	add_child(g1)
	var g2 := Button.new()
	g2.text = "一覧だけ作り直す"
	g2.tooltip_text = "生成はせず、ComfyUI にある最新の結果から合成・16色・一覧だけ作り直します"
	g2.pressed.connect(func() -> void: _run_pipeline("post"))
	add_child(g2)
	var g3 := Button.new()
	g3.text = "一覧を開く"
	g3.pressed.connect(_open_review)
	add_child(g3)
	# 元絵：構図がうまくいった過去の絵を選び、今の方式で描き直す
	var st := Label.new()
	st.text = "元絵（構図を残して描き直す）"
	add_child(st)
	src_scene = OptionButton.new()
	src_scene.item_selected.connect(func(_i: int) -> void: _show_source())
	add_child(src_scene)
	src_label = Label.new()
	src_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	src_label.custom_minimum_size = Vector2(160, 0)
	add_child(src_label)
	var srow := HBoxContainer.new()
	add_child(srow)
	var s1 := Button.new()
	s1.text = "元絵を選ぶ…"
	s1.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	s1.pressed.connect(_pick_source)
	srow.add_child(s1)
	var s2 := Button.new()
	s2.text = "外す"
	s2.pressed.connect(func() -> void: _set_source(""))
	srow.add_child(s2)
	var g4 := Button.new()
	g4.text = "元絵がある場面だけ作る"
	g4.tooltip_text = "元絵を選んだ場面だけ、元絵の構図のまま今の方式で描き直し、一覧を作ります"
	g4.pressed.connect(func() -> void: _run_pipeline("run", ["src"]))
	add_child(g4)
	pipe_buttons = [g1, g2, g4]
	_load_scenes()
	pipe_status = Label.new()
	pipe_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	pipe_status.custom_minimum_size = Vector2(160, 0)
	add_child(pipe_status)

	add_child(HSeparator.new())
	status = Label.new()
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	status.custom_minimum_size = Vector2(160, 0)
	status.text = "台本を選んで、プレビューか書き出しを押してください。"
	add_child(status)


func _refresh() -> void:
	var prev := ""
	if scen.item_count > 0 and scen.selected >= 0:
		prev = scen.get_item_text(scen.selected)
	scen.clear()
	var files := DirAccess.get_files_at("res://scenario")
	var names: Array = []
	for f in files:
		if f.ends_with(".txt") and not f.begins_with("_"):
			names.append(f)
	names.sort()
	for n in names:
		scen.add_item(n)
		if n == prev:
			scen.select(scen.item_count - 1)


func _on_record() -> void:
	var jobs: Array = []
	var variants: Array = [false]
	if chk_nt.button_pressed:
		variants.append(true)
	for nt in variants:
		if chk_h.button_pressed:
			jobs.append({"fmt": "16x9", "notext": nt})
		if chk_v.button_pressed:
			jobs.append({"fmt": "9x16", "notext": nt})
	if jobs.is_empty():
		status.text = "横長か縦長のどちらかにチェックを入れてください。"
		return
	_begin(jobs, true)


func _begin(jobs: Array, record: bool) -> void:
	if state != "idle":
		return
	if scen.item_count == 0 or scen.selected < 0:
		status.text = "scenario フォルダに台本（.txt）がありません。"
		return
	if EditorInterface.is_playing_scene():
		EditorInterface.stop_playing_scene()
	queue = jobs.duplicate()
	recording = record
	if record:
		saved_movie_file = str(ProjectSettings.get_setting(MOVIE_KEY, ""))
		if not EditorInterface.has_method("set_movie_maker_enabled"):
			status.text = "※ エディタ右上のフィルム（Movie Maker）ボタンを押して有効にしてから、もう一度書き出してください。"
	for b in buttons:
		(b as Button).disabled = true
	_next()


func _scenario_file() -> String:
	return scen.get_item_text(scen.selected)


func _next() -> void:
	if queue.is_empty():
		_finish()
		return
	var job: Dictionary = queue.pop_front()
	var notext: bool = job["notext"]
	var fmt: String = job["fmt"]
	# ゲーム側が読む設定
	var cf := ConfigFile.new()
	cf.set_value("run", "scenario", "res://scenario/" + _scenario_file())
	cf.set_value("run", "notext", notext)
	cf.save(RUN_CFG)
	# 画面の向き
	if fmt == "9x16":
		DirAccess.copy_absolute(ProjectSettings.globalize_path(VERTICAL_CFG), ProjectSettings.globalize_path(OVERRIDE))
	else:
		_remove_override()
	# 録画
	var label := ("横長" if fmt == "16x9" else "縦長") + ("・文字なし" if notext else "")
	if recording:
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://out"))
		var out := "res://out/%s_%s%s.avi" % [_scenario_file().get_basename(), fmt, "_notext" if notext else ""]
		ProjectSettings.set_setting(MOVIE_KEY, ProjectSettings.globalize_path(out))
		_set_movie_maker(true)
		status.text = "書き出し中：%s（あと%d本）\n終わるまで再生ウィンドウを閉じないでください。" % [label, queue.size()]
	else:
		_set_movie_maker(false)
		status.text = "プレビュー中：%s　（Esc で止まります）" % label
	EditorInterface.play_main_scene()
	state = "starting"
	wait_t = 0.0


func _process(delta: float) -> void:
	if not gallery_queue.is_empty():
		_gallery_step()
	if pipe_pid > 0:
		pipe_poll += delta
		if pipe_poll > 1.0:
			pipe_poll = 0.0
			_update_pipe_status()
	if state == "starting":
		wait_t += delta
		if EditorInterface.is_playing_scene() or wait_t > 8.0:
			state = "playing"
	elif state == "playing":
		if not EditorInterface.is_playing_scene():
			state = "idle_between"
			_next_after_stop()


func _next_after_stop() -> void:
	state = "idle"
	if queue.is_empty():
		_finish()
	else:
		state = "busy"
		_next()


func _finish() -> void:
	_remove_override()
	if recording:
		_set_movie_maker(false)
		ProjectSettings.set_setting(MOVIE_KEY, saved_movie_file)
		status.text = "書き出しが終わりました。「書き出し先を開く」で確認できます。\n（動画と一緒に、字幕 .srt とタイミング表 .csv もできています）"
	else:
		status.text = "プレビューが終わりました。"
	state = "idle"
	recording = false
	for b in buttons:
		(b as Button).disabled = false


func _set_movie_maker(on: bool) -> void:
	if EditorInterface.has_method("set_movie_maker_enabled"):
		EditorInterface.call("set_movie_maker_enabled", on)


func _remove_override() -> void:
	var p := ProjectSettings.globalize_path(OVERRIDE)
	if FileAccess.file_exists(p):
		DirAccess.remove_absolute(p)


func _open_out() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://out"))
	OS.shell_open(ProjectSettings.globalize_path("res://out"))


# ---------------------------------------------------------------- 絵づくり（ComfyUI）
func _workdir() -> String:
	var j = JSON.parse_string(FileAccess.get_file_as_string(PIPE_CONFIG))
	if j is Dictionary and j.has("workdir"):
		return str(j["workdir"])
	return ""


func _python_candidates() -> Array:
	# 1) 設定ファイルに書いた Python  2) Windows の py ランチャー  3) python
	var list: Array = []
	var cf := ConfigFile.new()
	if cf.load(PIPE_SETTINGS) == OK:
		var exe := str(cf.get_value("python", "exe", ""))
		if exe != "":
			list.append([exe, []])
	list.append(["py", ["-3"]])
	list.append(["python", []])
	return list


func _run_pipeline(mode: String, extra: Array = []) -> void:
	if pipe_pid > 0 and OS.is_process_running(pipe_pid):
		pipe_status.text = "絵づくりの途中です。終わるまでお待ちください。"
		return
	var script := ProjectSettings.globalize_path(PIPE_SCRIPT)
	for c in _python_candidates():
		var args: Array = (c[1] as Array).duplicate()
		args.append(script)
		args.append(mode)
		args.append_array(extra)
		var pid := OS.create_process(str(c[0]), PackedStringArray(args))
		if pid > 0:
			pipe_pid = pid
			for b in pipe_buttons:
				(b as Button).disabled = true
			pipe_status.text = "絵づくりを始めました（%s）…" % ("生成から" if mode == "run" else "一覧だけ")
			return
	pipe_status.text = "Python が見つかりません。tools/comfy/pipeline_settings.cfg の [python] exe= に python.exe の場所を書いてください。"


func _update_pipe_status() -> void:
	var wd := _workdir()
	var f := wd.path_join("pipeline_status.txt")
	var lines := FileAccess.get_file_as_string(f).strip_edges().split("\n")
	var tail := "\n".join(lines.slice(max(0, lines.size() - 3)))
	if OS.is_process_running(pipe_pid):
		pipe_status.text = tail if tail != "" else "準備中…"
	else:
		pipe_pid = -1
		for b in pipe_buttons:
			(b as Button).disabled = false
		pipe_status.text = (tail if tail != "" else "止まりました（Pillow と numpy が入った Python が必要です）") + "\n「一覧を開く」で確認できます。"


func _open_review() -> void:
	var p := _workdir().path_join("review").path_join("review.png")
	if FileAccess.file_exists(p):
		OS.shell_open(p)
	else:
		pipe_status.text = "まだ一覧がありません。「絵を作る」か「一覧だけ作り直す」を押してください。"


# ---------------------------------------------------------------- 元絵の指定
func _read_config() -> Dictionary:
	var j = JSON.parse_string(FileAccess.get_file_as_string(PIPE_CONFIG))
	return j if j is Dictionary else {}


func _load_scenes() -> void:
	src_scene.clear()
	var cfg := _read_config()
	for sc in cfg.get("scenes", []):
		src_scene.add_item("%s %s" % [sc.get("id", ""), sc.get("title", "")])
		src_scene.set_item_metadata(src_scene.item_count - 1, str(sc.get("id", "")))
	_show_source()


func _selected_scene_id() -> String:
	if src_scene.selected < 0:
		return ""
	return str(src_scene.get_item_metadata(src_scene.selected))


func _show_source() -> void:
	var sid := _selected_scene_id()
	for sc in _read_config().get("scenes", []):
		if str(sc.get("id", "")) == sid:
			var src = sc.get("source", null)
			src_label.text = ("元絵：" + str(src["path"]).get_file()) if src is Dictionary else "元絵：なし（絵コンテから描く）"


func _pick_source() -> void:
	if _selected_scene_id() == "":
		return
	if gallery == null:
		gallery = AcceptDialog.new()
		gallery.title = "元絵を選ぶ（クリックで決定）"
		gallery.ok_button_text = "閉じる"
		gallery.size = Vector2i(1360, 820)
		var v := VBoxContainer.new()
		gallery.add_child(v)
		gallery_info = Label.new()
		v.add_child(gallery_info)
		var sc := ScrollContainer.new()
		sc.custom_minimum_size = Vector2(1320, 740)
		sc.size_flags_vertical = Control.SIZE_EXPAND_FILL
		v.add_child(sc)
		gallery_grid = GridContainer.new()
		gallery_grid.columns = 5
		gallery_grid.add_theme_constant_override("h_separation", 8)
		gallery_grid.add_theme_constant_override("v_separation", 8)
		sc.add_child(gallery_grid)
		add_child(gallery)
	for c in gallery_grid.get_children():
		c.queue_free()
	# out フォルダ以下の png を全部集めて、新しい順に
	var files: Array = []
	_collect_pngs(_workdir().path_join("out"), files)
	files.sort_custom(func(a, b) -> bool: return a[1] > b[1])
	gallery_queue = []
	for f in files:
		gallery_queue.append(f[0])
	gallery_info.text = "場面%s の元絵にする絵をクリックしてください（%d 枚・新しい順）" % [_selected_scene_id(), files.size()]
	gallery.popup_centered()


func _collect_pngs(dir: String, out: Array) -> void:
	for f in DirAccess.get_files_at(dir):
		if f.to_lower().ends_with(".png"):
			var p := dir.path_join(f)
			out.append([p, FileAccess.get_modified_time(p)])
	for d in DirAccess.get_directories_at(dir):
		_collect_pngs(dir.path_join(d), out)


func _thumb(path: String) -> Texture2D:
	# 縮小画像は workdir/.thumbs に保存して使い回す（2回目から速い）
	var cache := _workdir().path_join(".thumbs").path_join(path.md5_text() + ".png")
	var img := Image.new()
	if FileAccess.file_exists(cache) and img.load(cache) == OK:
		return ImageTexture.create_from_image(img)
	if img.load(path) != OK:
		return null
	img.resize(THUMB.x, THUMB.y, Image.INTERPOLATE_BILINEAR)
	DirAccess.make_dir_recursive_absolute(cache.get_base_dir())
	img.save_png(cache)
	return ImageTexture.create_from_image(img)


func _gallery_step() -> void:
	# 1フレームに数枚ずつ並べる（エディタが固まらないように）
	if gallery == null or not gallery.visible:
		gallery_queue = []
		return
	for i in 4:
		if gallery_queue.is_empty():
			return
		var path: String = gallery_queue.pop_front()
		var tex := _thumb(path)
		if tex == null:
			continue
		var box := VBoxContainer.new()
		var b := TextureButton.new()
		b.texture_normal = tex
		b.tooltip_text = path
		b.pressed.connect(_on_gallery_pick.bind(path))
		box.add_child(b)
		var l := Label.new()
		l.text = path.get_base_dir().get_file() + " / " + path.get_file()
		l.add_theme_font_size_override("font_size", 11)
		l.custom_minimum_size = Vector2(THUMB.x, 0)
		l.clip_text = true
		box.add_child(l)
		gallery_grid.add_child(box)


func _on_gallery_pick(path: String) -> void:
	_set_source(path)
	gallery_queue = []
	gallery.hide()


func _set_source(path: String) -> void:
	var sid := _selected_scene_id()
	var cfg := _read_config()
	for sc in cfg.get("scenes", []):
		if str(sc.get("id", "")) != sid:
			continue
		if path == "":
			sc.erase("source")
		else:
			# 描き直しに使うワークフロー：1枚絵の場面はその場面のもの、背景と人物を分ける場面は「_full」
			var wf := str(sc.get("image", ""))
			if wf == "":
				wf = "S%s_full" % sid
			var old = sc.get("source", {})
			var den: float = old.get("denoise", 0.5) if old is Dictionary else 0.5
			sc["source"] = {"path": path, "wf": wf, "denoise": den}
	var f := FileAccess.open(PIPE_CONFIG, FileAccess.WRITE)
	f.store_string(JSON.stringify(cfg, "\t"))
	f.close()
	_show_source()
