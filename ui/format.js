"use strict";
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined&&text!==null)e.textContent=text;if(cls)e.className=cls;return e};
function inline(parent,text){
  const rx=/(\*\*[^*\n]+\*\*|\x60[^\x60\n]+\x60|\$\$[^$]+\$\$|\$[^$\n]+\$|\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\])/g;
  for(const part of text.split(rx)){
    if(part.startsWith("**")&&part.endsWith("**"))parent.append(el("strong",part.slice(2,-2)));
    else if(part.charCodeAt(0)===96)parent.append(el("code",part.slice(1,-1)));
    else if(window.temml&&/^(?:\$|\\[[(])/.test(part)&&part.length>2){
      const width=part.startsWith("$$")||part.startsWith("\\")?2:1;
      const span=el("span",null,"math");
      try{temml.render(part.slice(width,-width),span,{displayMode:part.startsWith("$$")||part.startsWith("\\["),throwOnError:true,trust:false,maxExpand:200});}
      catch{span.textContent=part}parent.append(span);
    }else parent.append(document.createTextNode(part));
  }
}
function article(text){
  const root=el("div",null,"article"),lines=String(text||"").split("\n");
  for(let i=0;i<lines.length;i++){
    let line=lines[i];
    if(line.startsWith("\x60\x60\x60")){
      const code=el("code"),pre=el("pre"),parts=[];
      while(++i<lines.length&&!lines[i].startsWith("\x60\x60\x60"))parts.push(lines[i]);
      for(const s of parts.join("\n").split(/\b(def|import|return|class|function|const|let|if|else|for|while|True|False|None|async|await)\b/)){
        code.append(/^(def|import|return|class|function|const|let|if|else|for|while|True|False|None|async|await)$/.test(s)?el("span",s,"kw"):document.createTextNode(s));
      }pre.append(code);root.append(pre);continue;
    }
    if(line.includes("|")&&i+1<lines.length&&/^\s*\|?[\s:\-|]+\|?\s*$/.test(lines[i+1])&&lines[i+1].includes("---")){
      const table=el("table");
      const row=(s,t)=>{const tr=el("tr");for(const v of s.trim().replace(/^\||\|$/g,"").split("|")){const c=el(t);inline(c,v.trim());tr.append(c)}table.append(tr)};
      row(line,"th");i++;while(i+1<lines.length&&lines[i+1].includes("|"))row(lines[++i],"td");root.append(table);continue;
    }
    if((line.trim()==="$$"||line.trim()==="\\[")&&i+1<lines.length){
      const end=line.trim()==="$$"?"$$":"\\]",parts=[];
      while(++i<lines.length&&lines[i].trim()!==end)parts.push(lines[i]);line="$$"+parts.join(" ")+"$$";
    }
    const heading=line.match(/^(#{1,5})\s+(.*)/);const block=el(heading?"h3":"p");
    inline(block,heading?heading[2]:line.replace(/^[-*] /,"• "));root.append(block);
  }
  return root;
}
function download(name,body,type="text/plain;charset=utf-8"){
  const link=el("a");link.href=URL.createObjectURL(new Blob([body],{type}));link.download=name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(link.href),2500);
}
function reference(s,format){
  const title=s.title||"",year=s.year||"n.d.",author=s.authors||"",url=s.url||"",journal=s.journal||"";
  const clean=x=>String(x).replace(/[{}\r\n]/g," ");
  if(format==="BibTeX")return "@misc{"+s.id+",\n  title = {"+clean(title)+"},\n  author = {"+clean(author)+"},\n  year = {"+clean(year)+"},\n  url = {"+clean(url)+"}\n}";
  if(format==="RIS")return ["TY  - GEN","TI  - "+clean(title),...author.split(/, |; /).filter(Boolean).map(a=>"AU  - "+clean(a)),"PY  - "+year,"JO  - "+clean(journal),"DO  - "+clean(s.doi||""),"UR  - "+clean(url),"ER  - "].join("\n");
  if(format==="Harvard")return [author,year,"‘"+title+"’",journal,url].filter(Boolean).join(", ")+".";
  return [author, "("+year+").",title+".",journal,url].filter(Boolean).join(" ");
}
