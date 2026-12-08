package vn.vinalite.camlink

import org.json.JSONObject

/** 2.17.8 — số điểm HIỆN cho người dùng = số ghim LiteMark hiện tại (core gắn "so_hien"); thiếu thì dùng số nội bộ. */
fun soHien(p: JSONObject): String = p.optString("so_hien").ifEmpty { p.optString("stt") }
