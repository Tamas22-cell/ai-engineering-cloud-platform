/** Strict comma-separated CSV profiler (browser-local, no network). */
export function parseCsv(input) {
  input = input.replace(/^\uFEFF/, '');
  const rows = [];
  let row = [], cell = '', state = 'start', touched = false;
  function endCell() {
    row.push(cell);
    cell = '';
    state = 'start';
    if (row.length > 200) throw new Error('Maximum 200 columns');
  }
  function endRow() {
    endCell();
    // Ignore truly blank physical lines, but preserve explicit empty fields.
    if (touched) rows.push(row);
    if (rows.length > 50001) throw new Error('Maximum 50,000 data rows');
    row = [];
    touched = false;
  }
  for (let i = 0; i < input.length; i++) {
    const ch = input[i];
    if (state === 'quoted') {
      if (ch === '"') {
        if (input[i+1] === '"') { cell += '"'; i++; }
        else state = 'closed';
      } else cell += ch;
      continue;
    }
    if (ch === ',') { touched = true; endCell(); continue; }
    if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && input[i+1] === '\n') i++;
      endRow();
      continue;
    }
    touched = true;
    if (ch === '"' && state === 'start') { state = 'quoted'; continue; }
    if (ch === '"' || state === 'closed') throw new Error('Invalid CSV quotation');
    cell += ch;
    state = 'plain';
  }
  if (state === 'quoted') throw new Error('Unclosed CSV quotation mark');
  if (touched) endRow();
  return rows;
}

export function profileCsv(input, name) {
  const records = parseCsv(input);
  if (records.length < 2) throw new Error('CSV must contain a header and at least one data row');
  const headers = records[0].map(value => value.trim());
  if (headers.some(h => !h) || new Set(headers).size !== headers.length) throw new Error('Column names must be unique and non-empty after trimming');
  const data = records.slice(1);
  if (data.some(row => row.length !== headers.length)) throw new Error('Inconsistent number of columns');
  const columns = headers.map((name,index) => {
    const values = data.map(row => row[index].trim());
    const unique = new Set(values.filter(Boolean));
    return {name,missing:values.filter(v=>!v).length,unique:unique.size,examples:[...unique].slice(0,3)};
  });
  const duplicateRows = data.length - new Set(data.map(row=>JSON.stringify(row))).size;
  return {name,rows:data.length,columns,duplicateRows};
}
