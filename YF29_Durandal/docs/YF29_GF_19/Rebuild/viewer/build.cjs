const fs = require("node:fs")
const path=require("node:path")
process.chdir(__dirname)
const mock=process.argv.includes("--mock")
const model=mock?"":fs.readFileSync(process.argv[2]||"../../../outputs/YF29_GF_19/YF29_GF_19.glb").toString("base64")
const js=require("esbuild").buildSync({entryPoints:["app.js"],bundle:true,write:false,minify:true,target:"es2020",legalComments:"inline",nodePaths:[path.resolve("node_modules")],define:{MOCK:String(mock)},alias:mock?{}:{}}).outputFiles[0].text
const html=fs.readFileSync("template.html","utf8").replace("{{APP}}",()=>js.replace(/<\/script/gi,"<\\/script")).replace("{{ASSET}}",()=>model)
fs.writeFileSync(mock?"mock.html":"Explore.html",html)
console.log("HTML size",html.length)
