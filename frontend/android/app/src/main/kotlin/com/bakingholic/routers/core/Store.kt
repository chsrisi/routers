package com.bakingholic.routers.core

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper

/** The offline buffer: points, heartbeats and events wait here until the server has them,
 *  photos until uploaded. Survives app kills and reboots. */
class Store private constructor(context: Context) :
    SQLiteOpenHelper(context.applicationContext, "routers.db", null, 1) {

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("CREATE TABLE queue (id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL, json TEXT NOT NULL)")
        db.execSQL(
            "CREATE TABLE photos (id INTEGER PRIMARY KEY AUTOINCREMENT, client_id TEXT NOT NULL, kind TEXT NOT NULL, " +
                "value TEXT, t TEXT NOT NULL, lat REAL, lng REAL, path TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0, error TEXT)",
        )
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = Unit

    @Synchronized
    fun enqueue(type: String, json: String) {
        writableDatabase.insert("queue", null, ContentValues().apply {
            put("type", type)
            put("json", json)
        })
    }

    data class Item(val id: Long, val type: String, val json: String)

    @Synchronized
    fun peek(limit: Int): List<Item> =
        readableDatabase.rawQuery("SELECT id, type, json FROM queue ORDER BY id LIMIT ?", arrayOf(limit.toString())).use { c ->
            buildList { while (c.moveToNext()) add(Item(c.getLong(0), c.getString(1), c.getString(2))) }
        }

    @Synchronized
    fun delete(ids: List<Long>) {
        if (ids.isEmpty()) return
        writableDatabase.execSQL("DELETE FROM queue WHERE id IN (${ids.joinToString(",")})")
    }

    @Synchronized
    fun pending(): Int =
        readableDatabase.rawQuery("SELECT COUNT(*) FROM queue", null).use { it.moveToFirst(); it.getInt(0) } +
            readableDatabase.rawQuery("SELECT COUNT(*) FROM photos WHERE sent = 0", null).use { it.moveToFirst(); it.getInt(0) }

    data class PhotoRow(
        val id: Long, val clientId: String, val kind: String, val value: String?, val t: String,
        val lat: Double?, val lng: Double?, val path: String, val sent: Boolean, val error: String?,
    )

    @Synchronized
    fun addPhoto(p: PhotoRow) {
        writableDatabase.insert("photos", null, ContentValues().apply {
            put("client_id", p.clientId)
            put("kind", p.kind)
            put("value", p.value)
            put("t", p.t)
            p.lat?.let { put("lat", it) }
            p.lng?.let { put("lng", it) }
            put("path", p.path)
        })
    }

    @Synchronized
    fun photos(unsentOnly: Boolean): List<PhotoRow> =
        readableDatabase.rawQuery(
            "SELECT id, client_id, kind, value, t, lat, lng, path, sent, error FROM photos" +
                (if (unsentOnly) " WHERE sent = 0" else "") + " ORDER BY id DESC LIMIT 50",
            null,
        ).use { c ->
            buildList {
                while (c.moveToNext()) add(
                    PhotoRow(
                        c.getLong(0), c.getString(1), c.getString(2), c.getString(3), c.getString(4),
                        if (c.isNull(5)) null else c.getDouble(5), if (c.isNull(6)) null else c.getDouble(6),
                        c.getString(7), c.getInt(8) == 1, c.getString(9),
                    ),
                )
            }
        }

    @Synchronized
    fun markPhoto(id: Long, sent: Boolean, error: String?) {
        writableDatabase.update("photos", ContentValues().apply {
            put("sent", if (sent) 1 else 0)
            put("error", error)
        }, "id = ?", arrayOf(id.toString()))
    }

    companion object {
        @Volatile private var instance: Store? = null
        fun get(context: Context): Store = instance ?: synchronized(this) { instance ?: Store(context).also { instance = it } }
    }
}
