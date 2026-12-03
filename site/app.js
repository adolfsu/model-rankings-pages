const data = window.MODEL_RANKINGS;
const rankings = document.querySelector('#rankings');
const result = document.querySelector('#result');
const search = document.querySelector('#search');
const buttons = [...document.querySelectorAll('.filters button')];
let group = 'all';

function element(tag, className, content) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (content !== undefined) item.textContent = content;
  return item;
}

function modelList(rows, showLicense) {
  const list = element('ol', 'model-list');
  for (const model of rows) {
    const row = element('li', 'model-row');
    const name = element('div', 'model-name', model.name);
    const badge = [model.organization, showLicense && model.license].filter(Boolean).join(' · ');
    if (badge) name.append(element('span', 'maker', badge));
    row.append(element('span', 'rank', `#${model.rank}`), name, element('span', 'score', model.metricLabel));
    list.append(row);
  }
  return list;
}

function rankCard(card, rows, isSearching) {
  const panel = element('article', 'card');
  panel.id = card.id;
  panel.dataset.group = card.group;
  const header = element('div', 'card-header');
  const date = element('time', 'source-date', card.sourceDate);
  date.dateTime = card.sourceDate;
  date.title = '源数据发布日期';
  header.append(element('h2', '', card.title), date);
  const showLicense = card.id === 'open';
  const topRows = isSearching ? rows : rows.slice(0, 5);
  panel.append(header, element('p', 'subtitle', card.subtitle), modelList(topRows, showLicense));

  if (!isSearching && rows.length > 5) {
    const details = element('details');
    details.append(element('summary', '', `展开其余 ${rows.length - 5} 个模型`), modelList(rows.slice(5), showLicense));
    panel.append(details);
  }

  const foot = element('div', 'card-foot');
  const source = element('a', '', `${card.sourceLabel} ↗`);
  source.href = card.sourceUrl;
  source.target = '_blank';
  source.rel = 'noopener';
  foot.append(element('span', '', `上游 ${card.modelCount} 个条目 · ${card.metricLabel}`), source);
  panel.append(foot, element('p', 'card-note', card.note));
  return panel;
}

function render() {
  const terms = search.value.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const visible = [];
  for (const card of data.cards) {
    if (group !== 'all' && card.group !== group) continue;
    const context = `${card.title} ${card.subtitle} ${card.sourceLabel}`.toLocaleLowerCase();
    const rows = card.rows.filter(model => {
      const text = `${context} ${model.name} ${model.organization} ${model.license}`.toLocaleLowerCase();
      return terms.every(term => text.includes(term));
    });
    if (rows.length) visible.push(rankCard(card, rows, terms.length > 0));
  }
  rankings.replaceChildren(...visible);
  result.textContent = visible.length ? `${visible.length} 个场景 · 每榜最多列出前 10 个条目` : '未在当前筛选的榜单条目中找到匹配项';
}

if (data?.schemaVersion === 1 && Array.isArray(data.cards) && data.cards.length) {
  const timestamp = document.querySelector('#updated');
  timestamp.dateTime = data.generatedAt;
  timestamp.textContent = new Intl.DateTimeFormat('zh-CN', {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Shanghai', hourCycle: 'h23',
  }).format(new Date(data.generatedAt));

  search.addEventListener('input', render);
  for (const button of buttons) {
    button.addEventListener('click', () => {
      group = button.dataset.group;
      for (const item of buttons) item.setAttribute('aria-pressed', String(item === button));
      render();
    });
  }
  render();
} else {
  document.querySelector('#updated').textContent = '暂不可用';
  result.textContent = '暂时无法读取榜单数据。可刷新页面，或查看下方原始榜单。';
  for (const control of [...buttons, search]) control.disabled = true;
}
