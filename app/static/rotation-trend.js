(() => {
  const colors = ['#006d77','#c2410c','#4338ca','#be185d','#15803d','#0369a1',
    '#854d0e','#9333ea','#475569','#b91c1c','#0891b2','#65a30d','#db2777',
    '#2563eb','#a16207','#7e22ce'];
  const fmt = value => Number.isFinite(value) ? value.toLocaleString('en-US', {maximumFractionDigits: 2}) : '—';

  window.renderRotationTrend = function (payload) {
    const root = document.getElementById('rotationTrend');
    if (!root) return;
    root.innerHTML = `
      <style>
        #rotationTrend {min-width:0; font-size:14px; color:var(--ink,#111827)}
        #rotationTrend .rt-controls, #rotationTrend .rt-key {display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}
        #rotationTrend button {background:white;color:inherit;border:1px solid #d9e0ea;
          border-radius:7px;padding:6px 10px;font-size:13px;min-height:32px;cursor:pointer;width:auto}
        #rotationTrend button[aria-pressed=true] {background:#e5f5f5;border-color:#087f8c}
        #rotationTrend .rt-key button {border-left:5px solid var(--series)}
        #rotationTrend .rt-key button[aria-pressed=false] {color:#667085;border-left-color:#ddd}
        #rotationTrend .rt-plot {overflow-x:auto}
        #rotationTrend svg {display:block;width:100%;min-width:580px;cursor:crosshair;font:12px system-ui}
        #rotationTrend .rt-detail {padding:10px;background:var(--surface-strong,#f0f3f8);
          border-radius:8px;line-height:1.6;font-variant-numeric:tabular-nums}
      </style>
      <h3>Money Flow Trend</h3>
      <p>Inferred pressure from price and volume · Green indicates accumulation, red indicates distribution. No dollar flows are measured.</p>
      <div class="rt-controls" role="group" aria-label="Universe"></div>
      <div class="rt-controls" role="group" aria-label="Trading days"></div>
      <div class="rt-controls" role="group" aria-label="Latest pressure ranking"></div>
      <div class="rt-key" role="group" aria-label="Toggle ETFs"></div>
      <div class="rt-plot"></div>
      <div class="rt-detail"></div>`;
    const [universe, periods, ranks] = root.querySelectorAll('.rt-controls');
    const key = root.querySelector('.rt-key');
    const plot = root.querySelector('.rt-plot');
    const detail = root.querySelector('.rt-detail');
    let themes = false, days = 14, filter = 'All', rows, dates, selected;

    function button(parent, label, active, click) {
      const el = document.createElement('button');
      el.type = 'button';
      el.textContent = label;
      el.setAttribute('aria-pressed', active);
      el.onclick = click;
      parent.append(el);
      return el;
    }

    function load() {
      const source = themes ? Object.values(payload.themes || {}).flat() : payload.sectors || [];
      rows = Array.from(new Map(source.map(row => [row.symbol, row])).values(), (row, i) => ({
        ...row, color: colors[i % colors.length],
        points: new Map((row.history || []).map(point => [point.date, point]))
      }));
      dates = [...new Set(rows.flatMap(row => [...row.points.keys()]))].sort();
      rank('All');
    }

    function rank(choice) {
      filter = choice;
      const score = row => row.points.get(dates.at(-1))?.score;
      const ranked = rows.filter(row => Number.isFinite(score(row)))
        .sort((a,b) => score(b) - score(a));
      selected = new Set(choice === 'All' ? rows :
        choice === 'Top 5' ? ranked.slice(0,5) : ranked.slice(-5));
      draw();
    }

    function draw() {
      root.querySelector('h3').textContent = days + '-Day ' + (themes ? 'Thematic' : 'Sector') + ' Money Flow Trend';
      universe.replaceChildren();
      periods.replaceChildren();
      ranks.replaceChildren();
      key.replaceChildren();
      ['Sectors','AI Infrastructure & Themes'].forEach((label,i) =>
        button(universe,label,themes === Boolean(i),() => { themes = Boolean(i); load(); }));
      for (const n of [14,30,60]) {
        button(periods,n + 'D',days === n,() => { days = n; draw(); });
      }
      for (const choice of ['All','Top 5','Bottom 5']) {
        button(ranks,choice,filter === choice,() => rank(choice));
      }
      for (const row of rows) {
        const el = button(key,row.symbol,selected.has(row),() => {
          if (selected.has(row)) selected.delete(row);
          else selected.add(row);
          filter = selected.size === rows.length ? 'All' : '';
          draw();
          key.children[rows.indexOf(row)].focus({preventScroll:true});
        });
        el.style.setProperty('--series',row.color);
        el.title = row.name;
      }

      const axis = dates.slice(-days);
      const width = Math.max(580, plot.clientWidth);
      const x = i => axis.length === 1 ? width/2 : 48 + (width-76)*i/(axis.length-1);
      const y = pressure => 150 - 1.3*pressure;
      const points = [];
      const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
      svg.setAttribute('viewBox', '0 0 ' + width + ' 318');
      svg.setAttribute('tabindex','0');
      svg.setAttribute('aria-label','Inferred pressure. Use arrow keys to inspect dates and ETFs.');
      function add(tag, attrs, label) {
        const el = document.createElementNS(svg.namespaceURI,tag);
        for (const [k,v] of Object.entries(attrs)) el.setAttribute(k,v);
        if (label !== undefined) el.textContent = label;
        svg.append(el);
        return el;
      }
      add('rect',{x:48,y:20,width:width-76,height:130,fill:'#e8f7ef'});
      add('rect',{x:48,y:150,width:width-76,height:130,fill:'#fff0ef'});
      for (const value of [100,50,0,-50,-100]) {
        add('line',{x1:48,x2:width-28,y1:y(value),y2:y(value),stroke:value ? '#d7e2e5' : '#64748b'});
        add('text',{x:39,y:y(value)+4,'text-anchor':'end',fill:'#475569'},value);
      }
      const ticks = Math.min(axis.length,Math.floor(width/72));
      for (let t=0;t<ticks;t++) {
        const i = Math.round(t*(axis.length-1)/Math.max(1,ticks-1));
        add('text',{x:x(i),y:302,'text-anchor':'middle',fill:'#475569'},axis[i].slice(5,10));
      }
      for (const row of selected) {
        let path = '', command = 'M';
        axis.forEach((date,i) => {
          const p = row.points.get(date);
          if (!Number.isFinite(p?.score)) { command = 'M'; return; }
          const pressure = 2*p.score-100;
          const cx = x(i), cy = y(pressure);
          path += command + cx + ' ' + cy;
          command = 'L';
          points.push({cx,cy,p,row,pressure,i});
          add('circle',{cx,cy,r:days === 14 ? 2.6 : 1.6,fill:row.color});
        });
        add('path',{d:path,stroke:row.color,fill:'none','stroke-width':2,'stroke-linejoin':'round'});
      }
      plot.replaceChildren();
      if (!points.length) {
        detail.textContent = !selected.size && rows.length && !filter ?
          'Select an ETF to display its trend.' : 'No pressure scores available for this selection.';
        return;
      }
      plot.append(svg);
      const cursor = add('line',{y1:20,y2:280,stroke:'#64748b','stroke-dasharray':'3 4'});
      const marker = add('circle',{r:6,stroke:'white','stroke-width':2});
      let current;
      function show(point) {
        current = point;
        const {cx,cy,p,row,pressure} = point;
        cursor.setAttribute('x1',cx);
        cursor.setAttribute('x2',cx);
        marker.setAttribute('cx',cx);
        marker.setAttribute('cy',cy);
        marker.setAttribute('fill',row.color);
        detail.textContent = [p.date,row.symbol + ' · ' + row.name,'Pressure ' + fmt(pressure),
          'Score ' + fmt(p.score) + '/100','vs SPY (pp) ' + fmt(p.rs),'vs QQQ (pp) ' + fmt(p.qqq_rs),
          'Momentum ' + fmt(p.momentum), ...['mfi','cmf','rvol','obv','adl'].map(k => k.toUpperCase() + ' ' + fmt(p[k]))].join('  |  ');
      }
      show(points.reduce((a,b) => a.i >= b.i ? a : b));
      svg.onpointermove = svg.onpointerdown = event => {
        const pos = new DOMPoint(event.clientX,event.clientY).matrixTransform(svg.getScreenCTM().inverse());
        const distance = pt => Math.hypot(pt.cx-pos.x,pt.cy-pos.y);
        show(points.reduce((a,b) => distance(a) < distance(b) ? a : b));
      };
      svg.onkeydown = event => {
        if (!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key)) return;
        event.preventDefault();
        const horizontal = ['ArrowLeft','ArrowRight'].includes(event.key);
        const list = points.filter(pt => horizontal ? pt.row === current.row : pt.i === current.i);
        const step = ['ArrowLeft','ArrowUp'].includes(event.key) ? -1 : 1;
        show(list[(list.indexOf(current)+step+list.length)%list.length]);
      };
    }
    load();
  };
})();
