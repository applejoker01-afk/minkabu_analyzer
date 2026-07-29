const DATA=[
    {r:1,c:'6758',n:'ソニーグループ',j:'strong',s:15,t:22,price:3329,target:4904},
    {r:2,c:'9984',n:'ソフトバンクＧ',j:'buy',s:10,t:18,price:3776,target:5218},
    {r:3,c:'7203',n:'トヨタ自動車',j:'buy',s:9,t:17,price:3384,target:4033},
    {r:4,c:'8411',n:'みずほＦＧ',j:'buy',s:4,t:12,price:6740,target:6920},
    {r:5,c:'8306',n:'三菱ＵＦＪＦＧ',j:'buy',s:5,t:12,price:2792,target:3060},
    {r:6,c:'7974',n:'任天堂',j:'buy',s:15,t:27,price:8809,target:12280},
    {r:7,c:'6501',n:'日立製作所',j:'strong',s:8,t:13,price:4800,target:5869},
    {r:8,c:'3064',n:'ＭｏｎｏｔａＲＯ',j:'neutral',s:1,t:11,price:1777,target:2335},
    {r:9,c:'9697',n:'カプコン',j:'strong',s:10,t:16,price:3481,target:4452},
    {r:10,c:'8058',n:'三菱商事',j:'buy',s:4,t:14,price:5404,target:5009},
    {r:11,c:'6670',n:'ＭＣＪ',j:'strong',s:1,t:1,price:1614,target:1700},
    {r:12,c:'3092',n:'ＺＯＺＯ',j:'strong',s:8,t:14,price:1150,target:1800},
    {r:13,c:'4751',n:'サイバーエージェント',j:'buy',s:9,t:17,price:1396,target:1858},
    {r:14,c:'2160',n:'ジーエヌアイＧ',j:'strong',s:3,t:3,price:3590,target:4300},
    {r:15,c:'9501',n:'東京電力ＨＤ',j:'neutral',s:0,t:2,price:640,target:355},
    {r:16,c:'8267',n:'イオン',j:'neutral',s:2,t:12,price:2700,target:1882},
    {r:17,c:'7011',n:'三菱重工業',j:'buy',s:10,t:14,price:4830,target:5326},
    {r:18,c:'8316',n:'三井住友ＦＧ',j:'buy',s:6,t:12,price:5638,target:5878},
    {r:19,c:'8031',n:'三井物産',j:'buy',s:7,t:14,price:4147,target:5009},
    {r:20,c:'6752',n:'パナソニックＨＤ',j:'buy',s:5,t:13,price:1961,target:2200},
    {r:21,c:'3632',n:'グリーＨＤ',j:'neutral',s:0,t:0,price:412,target:null},
    {r:22,c:'7550',n:'ゼンショーＨＤ',j:'buy',s:4,t:12,price:9406,target:11000},
    {r:23,c:'2768',n:'双日',j:'buy',s:3,t:8,price:4564,target:5000},
    {r:24,c:'9101',n:'日本郵船',j:'buy',s:5,t:11,price:4950,target:6200},
    {r:25,c:'4661',n:'オリエンタルランド',j:'buy',s:3,t:14,price:2680,target:3584},
    {r:26,c:'8591',n:'オリックス',j:'buy',s:4,t:8,price:4243,target:4640},
    {r:27,c:'9983',n:'ファーストリテイリング',j:'buy',s:6,t:14,price:67450,target:65560},
    {r:28,c:'6301',n:'コマツ',j:'neutral',s:1,t:13,price:5122,target:5546},
    {r:29,c:'1808',n:'長谷工コーポレーション',j:'neutral',s:0,t:0,price:2987,target:null},
    {r:30,c:'2432',n:'ディー・エヌ・エー',j:'buy',s:2,t:5,price:2413,target:3154},
    {r:31,c:'8515',n:'アイフル',j:'neutral',s:0,t:0,price:514,target:null},
    {r:32,c:'8473',n:'ＳＢＩホールディングス',j:'buy',s:2,t:6,price:2988,target:3685},
    {r:33,c:'4568',n:'第一三共',j:'strong',s:11,t:16,price:2832,target:4678},
    {r:34,c:'8001',n:'伊藤忠商事',j:'strong',s:8,t:14,price:6000,target:7500},
    {r:35,c:'7201',n:'日産自動車',j:'neutral',s:1,t:10,price:384,target:350},
    {r:36,c:'8604',n:'野村ホールディングス',j:'buy',s:3,t:8,price:1177,target:1500},
    {r:37,c:'7267',n:'ホンダ',j:'buy',s:5,t:18,price:1281,target:1557},
    {r:38,c:'7733',n:'オリンパス',j:'neutral',s:2,t:14,price:1395,target:1888},
    {r:39,c:'2702',n:'日本マクドナルドＨＤ',j:'neutral',s:0,t:5,price:6370,target:5100},
    {r:40,c:'4689',n:'ＬＩＮＥヤフー',j:'buy',s:6,t:13,price:394,target:557},
    {r:41,c:'4755',n:'楽天グループ',j:'neutral',s:1,t:10,price:954,target:800},
    {r:42,c:'2146',n:'ＵＴグループ',j:'buy',s:3,t:5,price:2805,target:3500},
    {r:43,c:'4369',n:'トリケミカル研究所',j:'neutral',s:0,t:0,price:2792,target:null},
    {r:44,c:'8002',n:'丸紅',j:'buy',s:6,t:14,price:4119,target:4751},
    {r:45,c:'5020',n:'ＥＮＥＯＳホールディングス',j:'buy',s:5,t:11,price:1028,target:1300},
    {r:46,c:'4502',n:'武田薬品工業',j:'buy',s:7,t:17,price:4506,target:5200},
    {r:47,c:'6701',n:'ＮＥＣ',j:'strong',s:5,t:8,price:5891,target:7000},
    {r:48,c:'4901',n:'富士フイルムＨＤ',j:'buy',s:6,t:11,price:3360,target:4000},
    {r:49,c:'2175',n:'エス・エム・エス',j:'buy',s:2,t:4,price:1373,target:1700},
    {r:50,c:'8410',n:'セブン銀行',j:'neutral',s:1,t:6,price:289,target:320},
    {r:51,c:'4519',n:'中外製薬',j:'buy',s:5,t:15,price:8374,target:9790},
    {r:52,c:'9104',n:'商船三井',j:'buy',s:4,t:10,price:4433,target:5500},
    {r:53,c:'9684',n:'スクウェア・エニックスＨＤ',j:'buy',s:6,t:11,price:3122,target:3800},
    {r:54,c:'8136',n:'サンリオ',j:'buy',s:5,t:8,price:5584,target:7000},
    {r:55,c:'4680',n:'ラウンドワン',j:'neutral',s:0,t:3,price:1014,target:900},
    {r:56,c:'6857',n:'アドバンテスト',j:'buy',s:8,t:21,price:20575,target:27150},
    {r:57,c:'6146',n:'ディスコ',j:'buy',s:10,t:21,price:43730,target:71500},
    {r:58,c:'9433',n:'ＫＤＤＩ',j:'buy',s:3,t:15,price:2689,target:2812},
    {r:59,c:'8035',n:'東京エレクトロン',j:'buy',s:12,t:22,price:31800,target:47741},
    {r:60,c:'3765',n:'ガンホー',j:'neutral',s:0,t:0,price:2475,target:null},
    {r:61,c:'8053',n:'住友商事',j:'buy',s:5,t:12,price:4898,target:6000},
    {r:62,c:'7751',n:'キヤノン',j:'neutral',s:1,t:10,price:4606,target:5030},
    {r:63,c:'6890',n:'フェローテック',j:'buy',s:2,t:3,price:4895,target:6000},
    {r:64,c:'7832',n:'バンダイナムコＨＤ',j:'buy',s:8,t:17,price:4077,target:5297},
    {r:65,c:'2337',n:'いちご',j:'buy',s:2,t:3,price:406,target:500},
    {r:66,c:'2124',n:'ジェイエイシーリクルート',j:'buy',s:3,t:6,price:1106,target:1500},
    {r:67,c:'1605',n:'ＩＮＰＥＸ',j:'neutral',s:2,t:11,price:3331,target:3910},
    {r:68,c:'7261',n:'マツダ',j:'buy',s:5,t:13,price:1143,target:1500},
    {r:69,c:'6753',n:'シャープ',j:'neutral',s:0,t:5,price:778,target:600},
    {r:70,c:'4063',n:'信越化学工業',j:'buy',s:10,t:17,price:4702,target:5582},
    {r:71,c:'2371',n:'カカクコム',j:'buy',s:4,t:9,price:2304,target:2800},
    {r:72,c:'7867',n:'タカラトミー',j:'neutral',s:1,t:4,price:2894,target:3200},
    {r:73,c:'2121',n:'ＭＩＸＩ',j:'buy',s:2,t:4,price:2897,target:3500},
    {r:74,c:'9202',n:'ＡＮＡホールディングス',j:'buy',s:5,t:11,price:2946,target:3500},
    {r:75,c:'8848',n:'レオパレス２１',j:'neutral',s:0,t:0,price:650,target:null},
    {r:76,c:'6323',n:'ローツェ',j:'buy',s:3,t:6,price:2096,target:2800},
    {r:77,c:'8892',n:'エスコン',j:'neutral',s:0,t:0,price:1043,target:null},
    {r:78,c:'6594',n:'ニデック',j:'buy',s:7,t:15,price:1969,target:2600},
    {r:79,c:'3397',n:'トリドールＨＤ',j:'buy',s:4,t:8,price:4492,target:5500},
    {r:80,c:'2158',n:'ＦＲＯＮＴＥＯ',j:'neutral',s:0,t:0,price:917,target:null},
    {r:81,c:'4819',n:'デジタルガレージ',j:'neutral',s:0,t:0,price:3025,target:null},
    {r:82,c:'5401',n:'日本製鉄',j:'neutral',s:2,t:10,price:603,target:688},
    {r:83,c:'3048',n:'ビックカメラ',j:'neutral',s:0,t:0,price:1598,target:null},
    {r:84,c:'6702',n:'富士通',j:'buy',s:7,t:14,price:4147,target:5200},
    {r:85,c:'9843',n:'ニトリＨＤ',j:'neutral',s:1,t:9,price:2702,target:2800},
    {r:86,c:'8750',n:'第一生命ＨＤ',j:'buy',s:4,t:10,price:1218,target:1500},
    {r:87,c:'9831',n:'ヤマダＨＤ',j:'neutral',s:0,t:0,price:478,target:null},
    {r:88,c:'9107',n:'川崎汽船',j:'neutral',s:1,t:8,price:2078,target:2000},
    {r:89,c:'4565',n:'ネクセラファーマ',j:'strong',s:3,t:4,price:887,target:2000},
    {r:90,c:'3382',n:'セブン＆アイＨＤ',j:'buy',s:5,t:13,price:2148,target:2800},
    {r:91,c:'6632',n:'ＪＶＣケンウッド',j:'neutral',s:0,t:0,price:1173,target:null},
    {r:92,c:'2914',n:'ＪＴ',j:'buy',s:3,t:10,price:5867,target:6500},
    {r:93,c:'3402',n:'東レ',j:'buy',s:4,t:10,price:1015,target:1200},
    {r:94,c:'9766',n:'コナミグループ',j:'strong',s:7,t:10,price:23835,target:32000},
    {r:95,c:'6728',n:'アルバック',j:'buy',s:3,t:7,price:6701,target:8000},
    {r:96,c:'9424',n:'日本通信',j:'neutral',s:0,t:0,price:144,target:null},
    {r:97,c:'7013',n:'ＩＨＩ',j:'buy',s:5,t:11,price:2785,target:3500},
    {r:98,c:'7725',n:'インターアクション',j:'neutral',s:0,t:0,price:1349,target:null},
    {r:99,c:'6988',n:'日東電工',j:'buy',s:6,t:12,price:3861,target:4800},
    {r:100,c:'8113',n:'ユニ・チャーム',j:'buy',s:6,t:13,price:915,target:1100},
    ];
    
    let filterMode='all';
    
    function pct(s,t){return t>0?Math.round(s/t*100):0;}
    function fmt(n){return n!=null?n.toLocaleString('ja-JP'):'-';}
    function sign(p,t){if(!p||!t)return '';const d=((t/p-1)*100);return (d>=0?'+':'')+d.toFixed(1)+'%';}
    
    function render(){
      const q=(document.getElementById('searchBox').value||'').toLowerCase();
      let shown=DATA.filter(d=>{
        if(filterMode==='strong'&&d.j!=='strong')return false;
        if(filterMode==='buy'&&d.j==='neutral')return false;
        if(q&&!d.n.toLowerCase().includes(q)&&!d.c.includes(q))return false;
        return true;
      });
      document.getElementById('cntLbl').textContent=shown.length+'件を表示中';
      document.getElementById('cV').textContent=shown.length;
      let html='';
      shown.forEach(d=>{
        const p=pct(d.s,d.t);
        const jcls=d.j==='strong'?'j-strong':d.j==='buy'?'j-buy':'j-neutral';
        const jlbl=d.j==='strong'?'強気買い':d.j==='buy'?'買い':'中立/売り';
        const updown=d.price&&d.target?sign(d.price,d.target):'';
        const barW=d.t>0?p:0;
        const analLine=d.t>0
          ?`<div class="bar-w"><div class="bar-bg"><div class="bar-f" style="width:${barW}%"></div></div><span style="font-size:10px;color:#888780">${d.s}/${d.t}人 ${p}%</span></div>`
          :`<span style="font-size:10px;color:#b4b2a9">-</span>`;
        html+=`<tr style="${d.j==='neutral'?'opacity:.55':''}">
          <td class="rank">${d.r}</td>
          <td><div class="nm">${d.n}</div><div class="cd">${d.c}</div></td>
          <td class="num">${fmt(d.price)}円</td>
          <td class="num">${d.target?fmt(d.target)+'円':'-'}${updown?'<br><span style="font-size:10px;color:#888780">'+updown+'</span>':''}</td>
          <td>${analLine}</td>
          <td style="text-align:center"><span class="judge ${jcls}">${jlbl}</span></td>
        </tr>`;
      });
      document.getElementById('tb').innerHTML=html||'<tr><td colspan="6" style="text-align:center;padding:20px;color:#888780">該当銘柄なし</td></tr>';
      document.getElementById('cS').textContent=DATA.filter(d=>d.j==='strong').length;
      document.getElementById('cB').textContent=DATA.filter(d=>d.j==='buy').length;
      document.getElementById('cN').textContent=DATA.filter(d=>d.j==='neutral').length;
    }
    
    // Add setF back to global window object so onclick="setF('all', this)" works from HTML
    window.setF = function(mode,btn){
      filterMode=mode;
      document.querySelectorAll('.filter-btn').forEach(b=>b.classList.remove('active'));
      btn.classList.add('active');
      render();
    }
    
    window.addEventListener('DOMContentLoaded', () => {
        document.getElementById('searchBox').addEventListener('input', render);
        render();
    });
