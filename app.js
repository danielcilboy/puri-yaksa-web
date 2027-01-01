const KEY='puriyaksa-v1',THEME_KEY='puriyaksa-theme',U={admin:['admin123','Admin'],kasir:['kasir123','Kasir']};
let D={tx:[],cat:['Kamar','Restoran','Perlengkapan','Listrik dan air','Gaji'],log:[]},me=null,tab='Catat',msg='',from='',to='',del=null;
try{D=JSON.parse(localStorage.getItem(KEY))||D}catch(e){}
let theme=localStorage.getItem(THEME_KEY)||'light';
document.documentElement.dataset.theme=theme;
const $=id=>document.getElementById(id),rp=n=>(n<0?'-':'')+'Rp'+Math.abs(n).toLocaleString('id-ID');
const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
function save(a){D.log.unshift([new Date().toLocaleString('id-ID'),me,a]);try{localStorage.setItem(KEY,JSON.stringify(D))}catch(e){msg='Data tidak bisa disimpan di browser ini.'}}
const tbl=(h,r)=>'<div class="wrap"><table><tr>'+h.map(x=>'<th>'+x+'</th>').join('')+'</tr>'+(r||'<tr><td colspan="7">Belum ada data.</td></tr>')+'</table></div>';
function book(list,edit){let s=0;const rows=[...D.tx].sort((a,b)=>a.d.localeCompare(b.d)).map(t=>{s+=t.t=='Masuk'?t.n:-t.n;return{...t,s}}).filter(list);
return tbl(['Tanggal','Keterangan','Kategori','Masuk','Keluar','Saldo'].concat(edit?['']:[]),rows.map(t=>`<tr><td>${esc(t.d)}</td><td>${esc(t.k)}</td><td>${esc(t.c)}</td><td class="n in">${t.t=='Masuk'?rp(t.n):''}</td><td class="n out">${t.t=='Keluar'?rp(t.n):''}</td><td class="n">${rp(t.s)}</td>${edit?`<td><button data-del="${esc(t.id)}">${del==t.id?'Yakin hapus?':'Hapus'}</button></td>`:''}</tr>`).join(''))}
const sum=(l,j)=>l.filter(t=>t.t==j).reduce((a,t)=>a+t.n,0);
function render(){
if(!me){$('app').innerHTML=`<h1>Puri Yaksa Hotel</h1><div class="box"><h2>Masuk ke buku kas</h2><form id="login"><label>Pengguna<input id="u" required></label><label>Kata sandi<input id="pw" type="password" required></label><button class="p">Masuk</button></form><p>Akun demo: admin / admin123 atau kasir / kasir123</p><div id="msg">${msg}</div></div>`;return}
const tabs=['Catat','Laporan'].concat(U[me][1]=='Admin'?['Kategori','Log','Cadangan']:[]);let v='';
if(tab=='Catat')v=`<div class="box"><form id="tx"><label>Tanggal<input id="d" type="date" required value="${new Date().toLocaleDateString('sv')}"></label><label>Jenis<select id="t"><option>Masuk</option><option>Keluar</option></select></label><label>Kategori<select id="c">${D.cat.map(c=>`<option>${esc(c)}</option>`).join('')}</select></label><label>Keterangan<input id="k"></label><label>Nominal (Rp)<input id="n" type="number"></label><button class="p">Simpan transaksi</button></form></div><div class="box"><h2>Buku kas</h2>${book(()=>true,U[me][1]=='Admin')}</div>`;
if(tab=='Laporan'){const f=t=>(!from||t.d>=from)&&(!to||t.d<=to),l=D.tx.filter(f);v=`<div class="box"><div class="row no"><label>Dari<input id="from" type="date" value="${from}"></label><label>Sampai<input id="to" type="date" value="${to}"></label><button type="button" id="print-report" class="p">Cetak laporan</button></div><h2>Laporan kas</h2><p>Periode ${from||'awal'} sampai ${to||'sekarang'}<br>Total masuk <b class="in">${rp(sum(l,'Masuk'))}</b>, total keluar <b class="out">${rp(sum(l,'Keluar'))}</b>, selisih <b>${rp(sum(l,'Masuk')-sum(l,'Keluar'))}</b></p>${book(f)}</div>`}
if(tab=='Kategori')v=`<div class="box"><form id="kat"><label>Kategori baru<input id="nk" required></label><button class="p">Tambah kategori</button></form><ul>${D.cat.map(c=>`<li>${esc(c)}</li>`).join('')}</ul></div>`;
if(tab=='Log')v=`<div class="box">${tbl(['Waktu','Pengguna','Aksi'],D.log.map(r=>'<tr>'+r.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join(''))}</div>`;
if(tab=='Cadangan')v=`<div class="box"><p>Salin teks ini untuk menyimpan cadangan. Untuk memulihkan, tempel cadangan lalu tekan Pulihkan data.</p><textarea id="bk">${esc(JSON.stringify(D))}</textarea><button id="restore" class="p">Pulihkan data</button></div>`;
$('app').innerHTML=`<h1>Puri Yaksa Hotel</h1><div class="saldo">Saldo ${rp(sum(D.tx,'Masuk')-sum(D.tx,'Keluar'))}</div><nav style="margin-top:12px">${tabs.map(x=>`<button data-tab="${x}" class="${x==tab?'on':''}">${x}</button>`).join('')}<button id="theme">Tema: ${theme=='dark'?'Gelap':'Terang'}</button><button id="exit">Keluar (${me})</button></nav><div id="msg">${msg}</div>${v}`}
$('app').addEventListener('submit',e=>{e.preventDefault();msg='';const f=e.target.id;
if(f=='login'){const u=$('u').value.trim();if(U[u]&&U[u][0]==$('pw').value){me=u;tab='Catat';save('Masuk ke sistem')}else msg='Pengguna atau kata sandi salah.'}
if(f=='tx'){const n=Number($('n').value),k=$('k').value.trim();if(!k||!(n>0)){$('msg').textContent='Isi keterangan dan nominal lebih dari 0.';return}D.tx.push({id:String(Date.now()),d:$('d').value,t:$('t').value,c:$('c').value,k,n});save('Menambah kas '+$('t').value.toLowerCase()+': '+k+' '+rp(n))}
if(f=='kat'){const k=$('nk').value.trim();if(k&&!D.cat.includes(k)){D.cat.push(k);save('Menambah kategori '+k)}else msg='Kategori kosong atau sudah ada.'}
render()});
$('app').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;msg='';
if(b.dataset.tab){tab=b.dataset.tab;del=null}else if(b.id=='exit'){me=null}
else if(b.id=='theme'){theme=theme=='dark'?'light':'dark';document.documentElement.dataset.theme=theme;try{localStorage.setItem(THEME_KEY,theme)}catch(e){}}
else if(b.id=='print-report'){window.print();return}
else if(b.dataset.del){if(del!=b.dataset.del)del=b.dataset.del;else{const t=D.tx.find(t=>t.id==del);D.tx=D.tx.filter(x=>x!=t);del=null;save('Menghapus transaksi: '+t.k+' '+rp(t.n))}}
else if(b.id=='restore'){try{const x=JSON.parse($('bk').value);if(![x.tx,x.cat,x.log].every(Array.isArray)||!x.tx.every(t=>typeof t.d=='string'&&typeof t.n=='number'))throw 0;D=x;save('Memulihkan data dari cadangan');msg='Data dipulihkan.'}catch(err){msg='Teks cadangan tidak valid.'}}
else return;render()});
$('app').addEventListener('change',e=>{if(e.target.id=='from'){from=e.target.value;render()}if(e.target.id=='to'){to=e.target.value;render()}});
render();
