const fs=require('fs'),path=require('path');
process.chdir(__dirname);
const deps=path.resolve('../../hd19/viewer/node_modules');
const es=require(require.resolve('esbuild',{paths:[__dirname,path.dirname(deps)]}));
const root=path.resolve('../../../outputs'),dir=root+'/YF29_FGB_29';
const app=es.buildSync({entryPoints:['app.js'],bundle:true,write:false,minify:true,format:'iife',target:'es2021',nodePaths:[deps],define:{CLIPS:fs.readFileSync('../clips.json','utf8').trim(),CAMERAS:fs.readFileSync('../cameras.json','utf8').trim()}}).outputFiles[0].text;
let html=fs.readFileSync('template.html','utf8').replace('{{APP}}',()=>app.replace(/<\/script/gi,'<\\/script'));
html=html.replace('{{DATA}}',()=>fs.readFileSync(dir+'/YF29_FGB_29.glb').toString('base64'));
fs.writeFileSync(dir+'/Explore.html',html);console.log('Explore.html',Buffer.byteLength(html),'bytes');
