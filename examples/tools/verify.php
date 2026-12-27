<?php
[$report, $expected] = json_decode(stream_get_contents(STDIN), true, 512, JSON_THROW_ON_ERROR);
$actual = $report['reachable'];
sort($actual);
sort($expected);
if ($actual !== $expected) {
    fwrite(STDERR, "Множества не совпадают\n");
    exit(2);
}
echo json_encode($report, JSON_THROW_ON_ERROR);
