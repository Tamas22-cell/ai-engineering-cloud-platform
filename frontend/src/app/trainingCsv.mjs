import { parseCsv } from './csvProfile.mjs';

export function parseTrainingCsv(input) {
  const rows = parseCsv(input).map(row => row.map(value => value.trim()));
  if (!rows.length || rows.some(row => row.length !== 2)) {
    throw new Error('Training CSV must contain exactly two columns: x,y.');
  }
  if (rows[0][0].toLowerCase() === 'x' && rows[0][1].toLowerCase() === 'y') rows.shift();
  if (rows.length < 50 || rows.length > 2000) throw new Error('50–2000 data rows are required (excluding header).');
  const decimal = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
  if (rows.some(row => row.some(value => !decimal.test(value) || !Number.isFinite(Number(value))))) {
    throw new Error('Only nonblank finite decimal x,y values are supported.');
  }
  return {xValues: rows.map(row=>Number(row[0])), yValues:rows.map(row=>Number(row[1]))};
}
