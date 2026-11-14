// NASA 3D Resources GLB (Draco + WebP) -> plain glTF for the Unity mission importer.
//
//   node scripts/missions/gltf_decompress.mjs <in.glb> <outDir>
//   python scripts/missions/webp_to_png.py <outDir>        (WebP textures -> PNG, rewrites the .gltf image uris)
//
// Writes <outDir>/model.gltf + model.bin + one file per image. Every Draco primitive is decoded with the draco3d
// package (the same Google decoder three.js uses) into ordinary float32 / uint32 accessors; nothing else changes:
// node names, transforms, hierarchy and materials are copied as they are. Unity has no built-in glTF importer and the
// project has no Blender, so the editor importer (MissionModelImporter.cs) reads this plain form.
import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'

const require = createRequire(new URL('../../frontend/package.json', import.meta.url))
const draco3d = require('draco3d')

const [, , inPath, outDir] = process.argv
if (!inPath || !outDir) {
  console.error('usage: node gltf_decompress.mjs <in.glb> <outDir>')
  process.exit(2)
}

function readGlb(p) {
  const b = fs.readFileSync(p)
  if (b.toString('ascii', 0, 4) !== 'glTF') throw new Error('not a GLB: ' + p)
  let off = 12, json = null, bin = null
  while (off < b.length) {
    const len = b.readUInt32LE(off), type = b.readUInt32LE(off + 4)
    const chunk = b.subarray(off + 8, off + 8 + len)
    if (type === 0x4e4f534a) json = JSON.parse(chunk.toString('utf8'))
    else if (type === 0x004e4942) bin = chunk
    off += 8 + len
  }
  return { json, bin }
}

const COMP = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }

async function main() {
  const decoderModule = await draco3d.createDecoderModule({})
  const { json, bin } = readGlb(inPath)
  fs.mkdirSync(outDir, { recursive: true })
  const view = (i) => {
    const bv = json.bufferViews[i]
    return bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength)
  }

  const parts = [] // new binary body
  let size = 0
  const newViews = []
  const newAccessors = []
  const push = (buf, target) => {
    const pad = (4 - (size % 4)) % 4
    if (pad) { parts.push(Buffer.alloc(pad)); size += pad }
    newViews.push({ buffer: 0, byteOffset: size, byteLength: buf.length, ...(target ? { target } : {}) })
    parts.push(buf); size += buf.length
    return newViews.length - 1
  }
  const addAccessor = (arr, type, componentType, target, minmax) => {
    const buf = Buffer.from(arr.buffer, arr.byteOffset, arr.byteLength)
    const bv = push(buf, target)
    const a = { bufferView: bv, componentType, count: arr.length / COMP[type], type }
    if (minmax) {
      const n = COMP[type], min = new Array(n).fill(Infinity), max = new Array(n).fill(-Infinity)
      for (let i = 0; i < arr.length; i++) { const k = i % n; if (arr[i] < min[k]) min[k] = arr[i]; if (arr[i] > max[k]) max[k] = arr[i] }
      a.min = min; a.max = max
    }
    newAccessors.push(a)
    return newAccessors.length - 1
  }

  // non-Draco accessors (e.g. animation) are copied with their views
  const accMap = new Map()
  const copyAccessor = (i) => {
    if (accMap.has(i)) return accMap.get(i)
    const a = json.accessors[i]
    if (a.bufferView === undefined) { newAccessors.push({ ...a }); accMap.set(i, newAccessors.length - 1); return newAccessors.length - 1 }
    const bv = json.bufferViews[a.bufferView]
    const nv = push(Buffer.from(view(a.bufferView)), bv.target)
    if (bv.byteStride) newViews[nv].byteStride = bv.byteStride
    newAccessors.push({ ...a, bufferView: nv })
    accMap.set(i, newAccessors.length - 1)
    return newAccessors.length - 1
  }

  let decoded = 0, tris = 0
  for (const mesh of json.meshes || []) {
    for (const prim of mesh.primitives) {
      const ext = prim.extensions && prim.extensions.KHR_draco_mesh_compression
      if (!ext) {
        for (const k of Object.keys(prim.attributes)) prim.attributes[k] = copyAccessor(prim.attributes[k])
        if (prim.indices !== undefined) prim.indices = copyAccessor(prim.indices)
        continue
      }
      const data = view(ext.bufferView)
      const decoder = new decoderModule.Decoder()
      const buffer = new decoderModule.DecoderBuffer()
      buffer.Init(new Int8Array(data.buffer, data.byteOffset, data.byteLength), data.byteLength)
      const geomType = decoder.GetEncodedGeometryType(buffer)
      if (geomType !== decoderModule.TRIANGULAR_MESH) throw new Error('only triangle meshes are supported')
      const dm = new decoderModule.Mesh()
      const st = decoder.DecodeBufferToMesh(buffer, dm)
      if (!st.ok()) throw new Error('draco decode failed: ' + st.error_msg())
      const nPts = dm.num_points(), nFaces = dm.num_faces()
      const attrs = {}
      for (const [name, uid] of Object.entries(ext.attributes)) {
        const att = decoder.GetAttributeByUniqueId(dm, uid)
        const n = att.num_components()
        const len = nPts * n
        const ptr = decoderModule._malloc(len * 4)
        decoder.GetAttributeDataArrayForAllPoints(dm, att, decoderModule.DT_FLOAT32, len * 4, ptr)
        const arr = new Float32Array(decoderModule.HEAPF32.buffer, ptr, len).slice()
        decoderModule._free(ptr)
        const type = n === 1 ? 'SCALAR' : n === 2 ? 'VEC2' : n === 3 ? 'VEC3' : 'VEC4'
        attrs[name] = addAccessor(arr, type, 5126, 34962, name === 'POSITION')
      }
      const ilen = nFaces * 3
      const iptr = decoderModule._malloc(ilen * 4)
      decoder.GetTrianglesUInt32Array(dm, ilen * 4, iptr)
      const idx = new Uint32Array(decoderModule.HEAPU32.buffer, iptr, ilen).slice()
      decoderModule._free(iptr)
      prim.attributes = attrs
      prim.indices = addAccessor(idx, 'SCALAR', 5125, 34963, false)
      delete prim.extensions.KHR_draco_mesh_compression
      if (!Object.keys(prim.extensions).length) delete prim.extensions
      decoderModule.destroy(dm); decoderModule.destroy(decoder); decoderModule.destroy(buffer)
      decoded++; tris += nFaces
    }
  }
  for (const s of json.skins || []) if (s.inverseBindMatrices !== undefined) s.inverseBindMatrices = copyAccessor(s.inverseBindMatrices)
  for (const an of json.animations || []) for (const smp of an.samplers) { smp.input = copyAccessor(smp.input); smp.output = copyAccessor(smp.output) }

  // images -> separate files (the WebP ones are converted to PNG by webp_to_png.py)
  ;(json.images || []).forEach((im, i) => {
    if (im.bufferView === undefined) return
    const ext = im.mimeType === 'image/webp' ? 'webp' : im.mimeType === 'image/jpeg' ? 'jpg' : 'png'
    const name = `image_${String(i).padStart(2, '0')}.${ext}`
    fs.writeFileSync(path.join(outDir, name), view(im.bufferView))
    delete im.bufferView
    im.uri = name
  })
  // textures that point at WebP through EXT_texture_webp keep that source as their plain source
  for (const t of json.textures || []) {
    const w = t.extensions && t.extensions.EXT_texture_webp
    if (w) { t.source = w.source; delete t.extensions.EXT_texture_webp; if (!Object.keys(t.extensions).length) delete t.extensions }
  }
  const strip = (list) => (list || []).filter((e) => e !== 'KHR_draco_mesh_compression' && e !== 'EXT_texture_webp')
  json.extensionsUsed = strip(json.extensionsUsed)
  json.extensionsRequired = strip(json.extensionsRequired)
  if (!json.extensionsUsed.length) delete json.extensionsUsed
  if (!json.extensionsRequired.length) delete json.extensionsRequired

  const body = Buffer.concat(parts)
  json.buffers = [{ uri: 'model.bin', byteLength: body.length }]
  json.bufferViews = newViews
  json.accessors = newAccessors
  json.asset = { ...json.asset, extras: { ...(json.asset.extras || {}), decompressedBy: 'scripts/missions/gltf_decompress.mjs', source: path.basename(inPath) } }
  fs.writeFileSync(path.join(outDir, 'model.bin'), body)
  fs.writeFileSync(path.join(outDir, 'model.gltf'), JSON.stringify(json, null, 1))
  console.log(`${path.basename(inPath)}: ${decoded} Draco primitives decoded, ${tris} triangles, ${(json.images || []).length} images -> ${outDir}`)
}

main().catch((e) => { console.error(e); process.exit(1) })
