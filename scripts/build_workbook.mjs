import fs from 'node:fs/promises';
import path from 'node:path';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const root = process.argv[2];
const out = process.argv[3];
if (!root || !out) throw new Error('Usage: node build_workbook.mjs <workspace-root> <output.xlsx>');

function parseCsv(csv) {
  const text = csv.trim();
  if (!text) return [[]];
  return text.split(/\r?\n/).map(line => {
    const cells = [];
    let quoted = false;
    let cell = '';
    for (let i = 0; i < line.length; i++) {
      const c = line[i];
      if (c === '"' && line[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = !quoted;
      else if (c === ',' && !quoted) { cells.push(cell); cell = ''; }
      else cell += c;
    }
    cells.push(cell);
    return cells;
  });
}

async function readCsv(filePath) { return parseCsv(await fs.readFile(filePath, 'utf8')); }
async function readCsvIfExists(filePath, fallbackRows) {
  try { return await readCsv(filePath); }
  catch { return fallbackRows; }
}

const dataDir = path.join(root, 'data');
const rows = await readCsv(path.join(dataDir, 'world_cup_matches.csv'));
const fixtureRows = await readCsv(path.join(dataDir, 'fixtures_2026.csv'));
const eloRows = await readCsv(path.join(dataDir, 'current_elo.csv'));
const modelRows = await readCsvIfExists(path.join(dataDir, 'match_model.csv'), [
  ['match_id','stage','home_team','away_team','home_elo','away_elo','lambda_home','lambda_away','home_win','draw','away_win','model_status','data_quality','notes','as_of','generated_at_utc'],
  ['','','','','','','','','','','','MODEL_NOT_RUN','LOW','Run score_model.py first.','','']
]);
const scoreRows = await readCsvIfExists(path.join(dataDir, 'score_probabilities.csv'), [
  ['match_id','home_team','away_team','scoreline','probability','model_status','betting_status','note'],
  ['','','','0-0','','MODEL_NOT_RUN','SKIP','Run score_model.py first.']
]);
const backtestRows = await readCsvIfExists(path.join(dataDir, 'backtest_summary.csv'), [
  ['scope','predictions','brier_score','log_loss','accuracy','avg_confidence','calibration_note','gate_status'],
  ['not_run',0,'','','','','NOT RUN','LOCKED']
]);
const calibrationRows = await readCsvIfExists(path.join(dataDir, 'calibration.csv'), [
  ['confidence_bucket','predictions','empirical_accuracy','note'],
  ['not_run',0,'','Run validate_model.py first.']
]);
const bettingRows = await readCsvIfExists(path.join(dataDir, 'betting_model_optimization.csv'), [
  ['data_mode','constraint_eligible','paper_trade_status','edge_threshold','kelly_fraction','single_cap','daily_cap','stop_loss','vig','trades','win_rate','ending_equity','pnl','roi_on_staked','max_drawdown','bootstrap_no_loss_probability','reason'],
  ['not_run','NO','LOCKED','', '', '', '', '', '', 0, '', '', '', '', '', '', 'Run optimize_betting_model.py first.']
]);
const bettingTradeRows = await readCsvIfExists(path.join(dataDir, 'betting_model_trades.csv'), [
  ['date','tournament','home_team','away_team','selection','actual','model_probability','synthetic_fair_probability','synthetic_decimal_odds','edge','stake','pnl','equity'],
  ['','','','','','','','','','','','','']
]);
const dutchSummaryRows = await readCsvIfExists(path.join(dataDir, 'dutch_hedge_summary.csv'), [
  ['scope_范围','capital_本金','match_exposure_fraction_单场投入比例','odds_赔率','break_even_probability_盈亏平衡概率','active_threshold_入场阈值','min_profit_probability','history_bets','history_skipped','historical_hit_rate','average_model_profit_probability','historical_pnl_per_200_exposure','historical_total_pnl_units','historical_max_drawdown_units','status_状态'],
  ['not_run','','','','','','','','','','','','','','Run dutch_hedge_model.py first.']
]);
const dutchThresholdRows = await readCsvIfExists(path.join(dataDir, 'dutch_hedge_thresholds.csv'), [
  ['scope_范围','threshold_入场最低盈利概率','break_even_probability_盈亏平衡概率','history_bets_历史入场数','history_skipped_历史跳过数','historical_hit_rate_历史命中率','average_model_profit_probability_平均模型盈利概率','pnl_per_trade_单笔平均盈亏','total_pnl_units_总盈亏单位','status_状态'],
  ['not_run','','','','','','','','','']
]);
const dutchFixtureRows = await readCsvIfExists(path.join(dataDir, 'dutch_hedge_fixtures.csv'), [
  ['match_id','match','model_home_win_胜','model_draw_平','model_away_win_负','cover_outcomes_覆盖结果','omit_outcome_放弃结果','profit_probability_盈利概率','home_stake_胜下注','draw_stake_平下注','away_stake_负下注','total_exposure_总投入','profit_if_covered_命中盈利','loss_if_omitted_未覆盖亏损','expected_pnl_期望收益','roi_on_exposure_投入收益率','active_threshold_入场阈值','break_even_probability_盈亏平衡概率','status_状态','note_备注'],
  ['','','','','','','','','','','','','','','','','','','','']
]);
const trueOddsRows = await readCsvIfExists(path.join(dataDir, 'worldcup_true_odds.csv'), [
  ['competition','sheet','date','home_team','away_team','home_goals','away_goals','avg_home_odds','avg_draw_odds','avg_away_odds','source','source_url'],
  ['not_imported','','','','','','','','','','','']
]);
const trueDutchSummaryRows = await readCsvIfExists(path.join(dataDir, 'true_odds_dutch_summary.csv'), [
  ['data_mode','constraint_eligible','paper_trade_status','min_profit_probability','min_expected_pnl','train_sheets','test_sheets','train_trades','train_hit_rate','train_total_pnl','train_avg_pnl_per_200','train_no_loss_probability','test_trades','test_hit_rate','test_total_pnl','test_avg_pnl_per_200','test_no_loss_probability','unmatched_odds_rows','note'],
  ['not_run','NO','LOCKED','','','','','','','','','','','','','','','','Run true_odds_dutch_model.py first.']
]);
const trueDutchTradeRows = await readCsvIfExists(path.join(dataDir, 'true_odds_dutch_trades.csv'), [
  ['date','competition','match','selected_覆盖','omitted_放弃','actual','profit_probability','expected_pnl','home_odds','draw_odds','away_odds','home_stake','draw_stake','away_stake','pnl','equity'],
  ['','','','','','','','','','','','','','','','']
]);
const flexibleSummaryRows = await readCsvIfExists(path.join(dataDir, 'flexible_real_odds_summary.csv'), [
  ['data_mode','constraint_eligible','paper_trade_status','exposure_fraction','min_profit_probability','min_edge','min_expected_pnl','train_rows','test_rows','train_trades','train_hit_rate','train_total_pnl','train_no_loss_probability','train_max_drawdown','test_trades','test_hit_rate','test_total_pnl','test_avg_pnl','test_no_loss_probability','test_max_drawdown','unmatched_odds_rows','note'],
  ['not_run','NO','LOCKED','','','','','','','','','','','','','','','','','','','Run flexible_real_odds_optimizer.py first.']
]);
const flexibleTradeRows = await readCsvIfExists(path.join(dataDir, 'flexible_real_odds_trades.csv'), [
  ['date','sheet','competition','match','selected','actual','profit_probability','break_even_probability','edge','expected_pnl','home_stake','draw_stake','away_stake','pnl','equity'],
  ['','','','','','','','','','','','','','','']
]);
const arbitrageSummaryRows = await readCsvIfExists(path.join(dataDir, 'arbitrage_summary.csv'), [
  ['strategy','period','capital','exposure_fraction','opportunities','total_pnl','avg_profit_per_trade','historical_no_loss_probability','constraint_eligible_70','paper_trade_status','note'],
  ['not_run','','','','','','','','NO','LOCKED','Run arbitrage_optimizer.py first.']
]);
const arbitrageTradeRows = await readCsvIfExists(path.join(dataDir, 'arbitrage_trades.csv'), [
  ['period','date','competition','match','home_odds_max','draw_odds_max','away_odds_max','inverse_sum','profit_margin','home_stake','draw_stake','away_stake','total_exposure','guaranteed_profit','actual','pnl','status','note'],
  ['','','','','','','','','','','','','','','','','','']
]);

const wb = Workbook.create();
const names = ['Cover','Raw_WC','Fixtures_2026','Raw_Elo','Raw_Odds','Odds_Input','Match_Model','Score_Probabilities','Bet_Decision','Betting_Model','Dutch_Hedge','True_Odds_Hedge','Flexible_Optimizer','Arbitrage','Backtest','Dashboard','Audit'];
for (const n of names) wb.worksheets.add(n);

const navy = '#17365D', blue = '#D9EAF7', yellow = '#FFF2CC', red = '#FCE4D6';
function title(sh, text, end = 'J1') {
  sh.getRange(`A1:${end}`).merge();
  sh.getRange('A1').values = [[text]];
  sh.getRange('A1').format = {fill: navy, font: {bold: true, color: '#FFFFFF', size: 14}, horizontalAlignment: 'left', verticalAlignment: 'center'};
  sh.getRange('A1').format.rowHeight = 26;
  sh.showGridLines = false;
}
function header(sh, range) {
  sh.getRange(range).format = {fill: navy, font: {bold: true, color: '#FFFFFF'}, horizontalAlignment: 'center', wrapText: true, borders: {preset: 'outside', style: 'thin', color: '#A6A6A6'}};
}
function safeRows(rows, width) {
  return rows.map(row => Array.from({length: width}, (_, i) => row[i] ?? ''));
}

const cover = wb.worksheets.getItem('Cover');
title(cover, 'World Cup Probability and Capital Protection System', 'J1');
cover.getRange('A3:B12').values = [
  ['version', '1.2 - simulation and audit workbook'],
  ['state', 'MODEL_READY_ODDS_REQUIRED - staking remains SKIP'],
  ['historical results', 'openfootball/worldcup settled rows only'],
  ['Elo', 'Local rolling Elo from international results CSV'],
  ['score model', 'Transparent Poisson model for probabilities; validation still required'],
  ['risk pool', 'Maximum 10% of total capital'],
  ['single trade cap', '0.25% of total capital'],
  ['daily cap', '0.75% of total capital'],
  ['tournament stop', '3.00% drawdown of total capital'],
  ['use note', 'No odds, no validation, or weak edge => SKIP. No automated betting.']
];
cover.getRange('A3:A12').format = {fill: blue, font: {bold: true}};
cover.getRange('B3:B12').format = {wrapText: true};
cover.getRange('B4').format = {fill: red, font: {bold: true, color: '#9C0006'}};
cover.getRange('A1:J15').format.columnWidth = 18;
cover.getRange('B3:B12').format.columnWidth = 65;

const raw = wb.worksheets.getItem('Raw_WC');
title(raw, 'Raw_WC - settled openfootball/worldcup rows', 'L1');
raw.getRange(`A3:L${rows.length + 2}`).values = safeRows(rows, 12);
header(raw, 'A3:L3');
raw.freezePanes.freezeRows(3);
raw.getRange('C4:C1000').format.numberFormat = 'yyyy-mm-dd';

const fixtures = wb.worksheets.getItem('Fixtures_2026');
title(fixtures, 'Fixtures_2026 - SCHEDULED ONLY / EXCLUDED FROM TRAINING', 'L1');
fixtures.getRange(`A3:L${fixtureRows.length + 2}`).values = safeRows(fixtureRows, 12);
header(fixtures, 'A3:L3');
fixtures.freezePanes.freezeRows(3);
fixtures.getRange('A4:L1000').format = {fill: yellow};

const elo = wb.worksheets.getItem('Raw_Elo');
title(elo, 'Raw_Elo - locally calculated ratings', 'F1');
elo.getRange(`A3:D${eloRows.length + 2}`).values = safeRows(eloRows, 4);
header(elo, 'A3:D3');
elo.freezePanes.freezeRows(3);

const rawOdds = wb.worksheets.getItem('Raw_Odds');
title(rawOdds, 'Raw_Odds - Football-Data real 1X2 odds / 真实胜平负赔率', 'U1');
rawOdds.getRange(`A3:U${trueOddsRows.length + 2}`).values = safeRows(trueOddsRows, 21);
header(rawOdds, 'A3:U3');
rawOdds.freezePanes.freezeRows(3);
rawOdds.getRange('A2:U2').merge();
rawOdds.getRange('A2').values = [['Source / 来源：football-data.co.uk World Cup XLSX; odds fields use average 1X2 closing/market odds where available.']];
rawOdds.getRange('A2').format = {fill: yellow, font: {bold: true}, wrapText: true};

const odds = wb.worksheets.getItem('Odds_Input');
title(odds, 'Odds_Input - manual legal odds snapshots', 'H1');
odds.getRange('A3:H5').values = [
  ['timestamp_utc','match_id','market','selection','decimal_odds','source','is_closing','status'],
  ['','','','','','','FALSE','INPUT REQUIRED'],
  ['','','','','','','FALSE','INPUT REQUIRED']
];
header(odds, 'A3:H3');
odds.getRange('A4:H1000').format.font = {color: '#0000FF'};

const model = wb.worksheets.getItem('Match_Model');
title(model, 'Match_Model - probability model output', 'P1');
model.getRange(`A3:P${modelRows.length + 2}`).values = safeRows(modelRows, 16);
header(model, 'A3:P3');
model.freezePanes.freezeRows(3);
model.getRange(`A4:P${modelRows.length + 2}`).format = {fill: yellow};
model.getRange(`I4:K${modelRows.length + 2}`).format.numberFormat = '0.00%';

const score = wb.worksheets.getItem('Score_Probabilities');
title(score, 'Score_Probabilities - exact-score probabilities for explanation only', 'H1');
score.getRange(`A3:H${scoreRows.length + 2}`).values = safeRows(scoreRows, 8);
header(score, 'A3:H3');
score.freezePanes.freezeRows(3);
score.getRange(`E4:E${scoreRows.length + 2}`).format.numberFormat = '0.00%';
score.getRange(`G4:G${scoreRows.length + 2}`).format = {fill: red, font: {bold: true, color: '#9C0006'}};

const bet = wb.worksheets.getItem('Bet_Decision');
title(bet, 'Bet_Decision - simulated position risk control', 'L1');
bet.getRange('A3:L5').values = [
  ['match_id','market','selection','model_probability','fair_market_probability','edge','quarter_kelly','stake_cap','paper_stake','decision','reason','timestamp_utc'],
  ['','','','','','','','','','SKIP','Odds input required / validation gate not passed',''],
  ['','','','','','','','','','SKIP','Odds input required / validation gate not passed','']
];
header(bet, 'A3:L3');
bet.getRange('J4:K1000').format = {fill: red, font: {bold: true, color: '#9C0006'}};

const bettingModel = wb.worksheets.getItem('Betting_Model');
title(bettingModel, 'Betting_Model - bankroll optimizer (synthetic odds locked)', 'Q1');
bettingModel.getRange(`A3:Q${bettingRows.length + 2}`).values = safeRows(bettingRows, 17);
header(bettingModel, 'A3:Q3');
bettingModel.freezePanes.freezeRows(3);
bettingModel.getRange(`C4:C${bettingRows.length + 2}`).format = {fill: red, font: {bold: true, color: '#9C0006'}};
bettingModel.getRange(`K4:K${bettingRows.length + 2}`).format.numberFormat = '0.00%';
bettingModel.getRange(`N4:P${bettingRows.length + 2}`).format.numberFormat = '0.00%';
bettingModel.getRange('A130:Q130').values = [['Selected-model simulated trades below. These use synthetic odds only and are not betting instructions.','','','','','','','','','','','','','','','','']];
bettingModel.getRange('A130:Q130').merge();
bettingModel.getRange('A130').format = {fill: yellow, font: {bold: true}, wrapText: true};
bettingModel.getRange(`A132:M${Math.min(bettingTradeRows.length + 131, 632)}`).values = safeRows(bettingTradeRows.slice(0, 501), 13);
header(bettingModel, 'A132:M132');

const dutch = wb.worksheets.getItem('Dutch_Hedge');
title(dutch, 'Dutch_Hedge - two-of-three 1X2 hedge / 二选三胜平负对冲模型', 'T1');
dutch.getRange('A3:T3').merge();
dutch.getRange('A3').values = [['Model note / 模型说明：Cover two 1X2 outcomes and leave one outcome uncovered. Higher hit probability comes with tail loss risk. 示例赔率 2.5/2.5/2.5 且本金200全投入时，命中覆盖结果净赚50，未覆盖结果出现亏200；盈亏平衡命中率为80%。']];
dutch.getRange('A3').format = {fill: yellow, font: {bold: true}, wrapText: true};
dutch.getRange(`A5:O${dutchSummaryRows.length + 4}`).values = safeRows(dutchSummaryRows, 15);
header(dutch, 'A5:O5');
dutch.getRange(`J6:K${dutchSummaryRows.length + 4}`).format.numberFormat = '0.00%';
dutch.getRange(`O6:O${dutchSummaryRows.length + 4}`).format = {fill: red, font: {bold: true, color: '#9C0006'}};
dutch.getRange('A10:J10').values = [['Threshold test / 入场阈值测试','','','','','','','','','']];
dutch.getRange('A10:J10').merge();
dutch.getRange('A10').format = {fill: blue, font: {bold: true}};
dutch.getRange(`A12:J${dutchThresholdRows.length + 11}`).values = safeRows(dutchThresholdRows, 10);
header(dutch, 'A12:J12');
dutch.getRange(`B13:C${dutchThresholdRows.length + 11}`).format.numberFormat = '0.00%';
dutch.getRange(`F13:G${dutchThresholdRows.length + 11}`).format.numberFormat = '0.00%';
dutch.getRange('A30:T30').values = [['Future fixtures / 后续比赛模拟分配：status=SIMULATED_ENTRY 表示满足当前阈值；SKIP_BELOW_THRESHOLD 表示模型胜率不足。仍需真实赔率确认。','','','','','','','','','','','','','','','','','','','']];
dutch.getRange('A30:T30').merge();
dutch.getRange('A30').format = {fill: blue, font: {bold: true}, wrapText: true};
dutch.getRange(`A32:T${dutchFixtureRows.length + 31}`).values = safeRows(dutchFixtureRows, 20);
header(dutch, 'A32:T32');
dutch.getRange(`C33:E${dutchFixtureRows.length + 31}`).format.numberFormat = '0.00%';
dutch.getRange(`H33:H${dutchFixtureRows.length + 31}`).format.numberFormat = '0.00%';
dutch.getRange(`P33:R${dutchFixtureRows.length + 31}`).format.numberFormat = '0.00%';
dutch.getRange(`S33:S${dutchFixtureRows.length + 31}`).format = {fill: red, font: {bold: true, color: '#9C0006'}};

const trueHedge = wb.worksheets.getItem('True_Odds_Hedge');
title(trueHedge, 'True_Odds_Hedge - real-odds two-of-three hedge / 真实赔率二选三对冲', 'S1');
trueHedge.getRange('A3:S3').merge();
trueHedge.getRange('A3').values = [['Validation note / 验证说明：Parameters are trained on historical World Cup odds and tested on later sheets. A 1-trade or 2-trade test is not enough to prove 80% no-loss probability.']];
trueHedge.getRange('A3').format = {fill: yellow, font: {bold: true}, wrapText: true};
trueHedge.getRange(`A5:S${trueDutchSummaryRows.length + 4}`).values = safeRows(trueDutchSummaryRows, 19);
header(trueHedge, 'A5:S5');
trueHedge.freezePanes.freezeRows(5);
trueHedge.getRange(`B6:C${trueDutchSummaryRows.length + 4}`).format = {fill: red, font: {bold: true, color: '#9C0006'}};
trueHedge.getRange(`I6:I${trueDutchSummaryRows.length + 4}`).format.numberFormat = '0.00%';
trueHedge.getRange(`L6:L${trueDutchSummaryRows.length + 4}`).format.numberFormat = '0.00%';
trueHedge.getRange(`N6:N${trueDutchSummaryRows.length + 4}`).format.numberFormat = '0.00%';
trueHedge.getRange(`Q6:Q${trueDutchSummaryRows.length + 4}`).format.numberFormat = '0.00%';
trueHedge.getRange('A85:P85').values = [['Selected validation trades / 选中模型在验证集的交易：if test_trades is very small, treat as diagnostic only. 验证笔数很少时只作诊断，不可当作稳定胜率。','','','','','','','','','','','','','','','']];
trueHedge.getRange('A85:P85').merge();
trueHedge.getRange('A85').format = {fill: blue, font: {bold: true}, wrapText: true};
trueHedge.getRange(`A87:P${trueDutchTradeRows.length + 86}`).values = safeRows(trueDutchTradeRows, 16);
header(trueHedge, 'A87:P87');
trueHedge.getRange(`G88:G${trueDutchTradeRows.length + 86}`).format.numberFormat = '0.00%';

const flex = wb.worksheets.getItem('Flexible_Optimizer');
title(flex, 'Flexible_Optimizer - free stake sizing on real 1X2 odds / 真实赔率自由仓位优化', 'V1');
flex.getRange('A3:V3').merge();
flex.getRange('A3').values = [['Model note / 模型说明：The optimizer can choose one, two, or three 1X2 outcomes and freely scale match exposure. Exact-score markets are excluded until historical correct-score odds are supplied. 当前未纳入比分投注，因为缺少真实历史比分赔率。']];
flex.getRange('A3').format = {fill: yellow, font: {bold: true}, wrapText: true};
flex.getRange(`A5:V${flexibleSummaryRows.length + 4}`).values = safeRows(flexibleSummaryRows, 22);
header(flex, 'A5:V5');
flex.freezePanes.freezeRows(5);
flex.getRange(`B6:C${flexibleSummaryRows.length + 4}`).format = {fill: red, font: {bold: true, color: '#9C0006'}};
flex.getRange(`K6:K${flexibleSummaryRows.length + 4}`).format.numberFormat = '0.00%';
flex.getRange(`M6:N${flexibleSummaryRows.length + 4}`).format.numberFormat = '0.00%';
flex.getRange(`P6:P${flexibleSummaryRows.length + 4}`).format.numberFormat = '0.00%';
flex.getRange(`S6:T${flexibleSummaryRows.length + 4}`).format.numberFormat = '0.00%';
flex.getRange('A85:O85').values = [['Selected validation trades / 选中验证交易：empty means no strategy met the 80% no-loss and drawdown constraints. 若为空，表示没有模型通过约束。','','','','','','','','','','','','','','']];
flex.getRange('A85:O85').merge();
flex.getRange('A85').format = {fill: blue, font: {bold: true}, wrapText: true};
flex.getRange(`A87:O${flexibleTradeRows.length + 86}`).values = safeRows(flexibleTradeRows, 15);
header(flex, 'A87:O87');

const arb = wb.worksheets.getItem('Arbitrage');
title(arb, 'Arbitrage - 1X2 max-odds arbitrage / 胜平负最高赔率套利', 'R1');
arb.getRange('A3:R3').merge();
arb.getRange('A3').values = [['Model note / 模型说明：This is not prediction. It covers home/draw/away using H-Max/D-Max/A-Max. If inverse_sum < 1, all outcomes are covered with theoretical profit. Requires simultaneous executable odds; limits, latency, cancellation and account restrictions are not in historical data.']];
arb.getRange('A3').format = {fill: yellow, font: {bold: true}, wrapText: true};
arb.getRange(`A5:K${arbitrageSummaryRows.length + 4}`).values = safeRows(arbitrageSummaryRows, 11);
header(arb, 'A5:K5');
arb.getRange(`H6:H${arbitrageSummaryRows.length + 4}`).format.numberFormat = '0.00%';
arb.getRange(`I6:J${arbitrageSummaryRows.length + 4}`).format = {fill: red, font: {bold: true, color: '#9C0006'}};
arb.getRange('A12:R12').values = [['Arbitrage trades / 套利交易明细：stake columns show the equal-return allocation for total exposure.','','','','','','','','','','','','','','','','','']];
arb.getRange('A12:R12').merge();
arb.getRange('A12').format = {fill: blue, font: {bold: true}, wrapText: true};
arb.getRange(`A14:R${arbitrageTradeRows.length + 13}`).values = safeRows(arbitrageTradeRows, 18);
header(arb, 'A14:R14');
arb.freezePanes.freezeRows(14);
arb.getRange(`I15:I${arbitrageTradeRows.length + 13}`).format.numberFormat = '0.00%';
arb.getRange(`Q15:Q${arbitrageTradeRows.length + 13}`).format = {fill: red, font: {bold: true, color: '#9C0006'}};

const back = wb.worksheets.getItem('Backtest');
title(back, 'Backtest - rolling validation and paper tracking', 'N1');
back.getRange(`A3:H${backtestRows.length + 2}`).values = safeRows(backtestRows, 8);
header(back, 'A3:H3');
back.getRange('J3:M3').values = [['confidence_bucket','predictions','empirical_accuracy','note']];
back.getRange(`J4:M${calibrationRows.length + 2}`).values = safeRows(calibrationRows.slice(1), 4);
header(back, 'J3:M3');
back.getRange(`H4:H${backtestRows.length + 2}`).format = {fill: red, font: {bold: true, color: '#9C0006'}};
back.getRange(`L4:L${calibrationRows.length + 2}`).format.numberFormat = '0.00%';

const dash = wb.worksheets.getItem('Dashboard');
title(dash, 'Dashboard - model and risk state', 'H1');
dash.getRange('A3:B17').values = [
  ['check','status'],
  ['settled World Cup rows', '=COUNTA(\'Raw_WC\'!A4:A1000)'],
  ['scheduled 2026 fixtures', '=COUNTA(\'Fixtures_2026\'!A4:A1000)'],
  ['local Elo', 'READY - locally calculated'],
  ['score model', '=COUNTA(\'Match_Model\'!A4:A1000)&" fixtures scored"'],
  ['bankroll optimizer', '=INDEX(\'Betting_Model\'!C4:C4,1)&" / synthetic odds only"'],
  ['Dutch hedge 二选三', '=INDEX(\'Dutch_Hedge\'!O6:O6,1)&" / odds assumption only"'],
  ['True odds hedge 真实赔率', '=INDEX(\'True_Odds_Hedge\'!C6:C6,1)&" / test N="&INDEX(\'True_Odds_Hedge\'!M6:M6,1)'],
  ['Flexible optimizer 自由仓位', '=INDEX(\'Flexible_Optimizer\'!C6:C6,1)&" / no-loss="&TEXT(INDEX(\'Flexible_Optimizer\'!S6:S6,1),"0.0%")'],
  ['Arbitrage 赔率套利', '=INDEX(\'Arbitrage\'!I7:I7,1)&" / test opp="&INDEX(\'Arbitrage\'!E7:E7,1)'],
  ['odds snapshots', 'INPUT REQUIRED'],
  ['validation gate', 'LOCKED - real odds + paper tracking not passed'],
  ['paper trade eligibility', 'SKIP'],
  ['risk mode', 'capital protection: 90%+ outside event risk'],
  ['disclaimer', 'Probabilities are not profit guarantees; no auto-betting or betting-account connection.']
];
header(dash, 'A3:B3');
dash.getRange('B8:B10').format = {fill: red, font: {bold: true, color: '#9C0006'}};
dash.getRange('B11:B12').format = {fill: yellow, wrapText: true};

const audit = wb.worksheets.getItem('Audit');
title(audit, 'Audit - data sources and gates', 'H1');
audit.getRange('A3:H8').values = [
  ['source_id','artifact','coverage','records','import_status','elo_status','fetched_at','note'],
  ['openfootball/worldcup','worldcup-master.zip','1930-2022 plus settled 2026','=COUNTA(\'Raw_WC\'!A4:A1000)','OK','N/A',new Date().toISOString(),'Settled matches only. Scheduled fixtures are excluded from training/backtests.'],
  ['openfootball/user-pasted snapshot','fixtures_2026.csv','scheduled 2026','=COUNTA(\'Fixtures_2026\'!A4:A1000)','OK','N/A',new Date().toISOString(),'Fixture source is auditable snapshot, not a live FIFA API.'],
  ['martj42/international_results','results.csv','global international matches','49449','OK','READY','2026-06-23','Local Elo replaces unavailable eloratings.net dependency.'],
  ['score_model.py','match_model.csv + score_probabilities.csv','scheduled fixtures','=COUNTA(\'Match_Model\'!A4:A1000)','OK','READY',new Date().toISOString(),'Probabilities only; staking remains SKIP until odds and validation pass.'],
  ['manual odds','not supplied','live snapshots',0,'NOT RUN','N/A','', 'Only complete, legal manual odds snapshots are accepted in v1.']
];
header(audit, 'A3:H3');
audit.getRange('A4:H100').format.wrapText = true;

for (const n of names) {
  const sh = wb.worksheets.getItem(n);
  sh.getUsedRange().format.autofitColumns();
  sh.getUsedRange().format.autofitRows();
}

await fs.mkdir(path.dirname(out), {recursive: true});
const file = await SpreadsheetFile.exportXlsx(wb);
await file.save(out);
