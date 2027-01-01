import { useEffect, useRef, useState } from 'react'
import {
    Alert, AlertIcon, Badge, Box, Button, Flex, HStack, SimpleGrid,
    Skeleton, Stat, StatLabel, StatNumber, Text, VStack, useColorMode,
    Table, Thead, Tbody, Tr, Th, Td,
} from '@chakra-ui/react'
import {
    CartesianGrid, ComposedChart, Line, ResponsiveContainer,
    Tooltip, XAxis, YAxis,
} from 'recharts'
import SearchBar from './SearchBar'
import { predictionsApi } from '../services/api'

interface ForecastPoint { date: string; predicted: number; upper: number; lower: number }
interface Metric { horizon_bars: number; samples: number; model_mae: number; naive_mae: number }
interface Projection {
    symbol: string; current_price: number; predicted_price: number;
    source: string; source_as_of: string; source_stale: boolean;
    source_age_calendar_days: number; forecast: ForecastPoint[];
    validation: { method: string; metrics: Metric[] };
    interval_method: string; disclaimer: string;
}

const currency = (value: number) => '₹' + value.toLocaleString('en-IN', { maximumFractionDigits: 2 })

function isProjection(data: unknown): data is Projection {
    if (!data || typeof data !== 'object') return false
    const x = data as Partial<Projection>
    return typeof x.source_as_of === 'string' && x.source === 'yahoo_finance_daily_history'
        && typeof x.source_stale === 'boolean' && typeof x.source_age_calendar_days === 'number'
        && typeof x.current_price === 'number' && Number.isFinite(x.current_price)
        && typeof x.predicted_price === 'number' && Number.isFinite(x.predicted_price)
        && Array.isArray(x.forecast) && Array.isArray(x.validation?.metrics)
        && typeof x.disclaimer === 'string' && typeof x.interval_method === 'string'
}

export default function PredictionDashboard({ defaultSymbol = 'RELIANCE' }: { defaultSymbol?: string }) {
    const { colorMode } = useColorMode()
    const [symbol, setSymbol] = useState(defaultSymbol)
    const [refresh, setRefresh] = useState(0)
    const [loading, setLoading] = useState(true)
    const [data, setData] = useState<Projection | null>(null)
    const [error, setError] = useState(false)
    const sequence = useRef(0)

    useEffect(() => {
        const id = ++sequence.current
        setLoading(true)
        setData(null)
        setError(false)
        predictionsApi.getWeekly(symbol).then(response => {
            if (sequence.current !== id) return
            const result = response.data?.data
            if (response.data?.success && isProjection(result)) setData(result)
            else setError(true)
        }).catch(() => {
            if (sequence.current === id) setError(true)
        }).finally(() => {
            if (sequence.current === id) setLoading(false)
        })
        return () => { sequence.current++ }
    }, [symbol, refresh])

    return (
        <VStack spacing={6} align="stretch">
            <Flex justify="space-between" align="center" wrap="wrap" gap={4}>
                <VStack align="start" spacing={0}>
                    <Text fontSize="2xl" fontWeight="800">Historical price projection</Text>
                    <Badge colorScheme="blue">Educational • not a live quote</Badge>
                </VStack>
                <HStack>
                    <SearchBar placeholder="Search another stock..." onSelect={stock => setSymbol(stock.symbol)} />
                    <Button size="sm" onClick={() => setRefresh(x => x + 1)} isLoading={loading}>Refresh</Button>
                </HStack>
            </Flex>
            {loading && <Skeleton height="350px" borderRadius="xl" />}
            {error && (
                <Alert status="warning"><AlertIcon />Historical observations unavailable, insufficient, or the server is running an older projection API. No simulated price is shown. Try refreshing later.</Alert>
            )}
            {data && !loading && (
                <>
                    <Alert status={data.source_stale ? 'warning' : 'info'}>
                        <AlertIcon />
                        Yahoo Finance adjusted daily closes as of {data.source_as_of} ({data.source_age_calendar_days} calendar days old).
                        {data.source_stale ? ' Older than four calendar days; may be stale.' : ' Not a real-time market quote.'}
                    </Alert>
                    <SimpleGrid columns={{ base: 1, md: 2 }} spacing={4}>
                        <Stat><StatLabel>Last completed adjusted close</StatLabel><StatNumber>{currency(data.current_price)}</StatNumber></Stat>
                        <Stat><StatLabel>7 observed-bar-step scenario</StatLabel><StatNumber>{currency(data.predicted_price)}</StatNumber></Stat>
                    </SimpleGrid>
                    <Box h="350px">
                        <ResponsiveContainer width="100%" height="100%">
                            <ComposedChart data={data.forecast}>
                                <CartesianGrid strokeDasharray="3 3" stroke={colorMode === 'dark' ? '#4A5568' : '#E2E8F0'} />
                                <XAxis dataKey="date" /><YAxis domain={['auto', 'auto']} />
                                <Tooltip formatter={(value: number) => currency(value)} />
                                <Line type="linear" dataKey="upper" name="Empirical upper range" stroke="#718096" dot={false} strokeDasharray="4 4" />
                                <Line type="linear" dataKey="predicted" name="Projection" stroke="#3182CE" />
                                <Line type="linear" dataKey="lower" name="Empirical lower range" stroke="#718096" dot={false} strokeDasharray="4 4" />
                            </ComposedChart>
                        </ResponsiveContainer>
                    </Box>
                    <Text fontSize="sm">{data.interval_method}. Steps are not exchange-calendar dates.</Text>
                    <Box overflowX="auto">
                        <Text fontWeight="bold">Chronological historical validation</Text>
                        <Text fontSize="sm">{data.validation.method}. Absolute error is not a probability of profit.</Text>
                        <Table size="sm">
                            <Thead><Tr><Th>Bar horizon</Th><Th>Historical origins</Th><Th>Model MAE</Th><Th>Last-close baseline MAE</Th></Tr></Thead>
                            <Tbody>{data.validation.metrics.map(m => <Tr key={m.horizon_bars}>
                                <Td>{m.horizon_bars}</Td><Td>{m.samples}</Td><Td>{currency(m.model_mae)}</Td><Td>{currency(m.naive_mae)}</Td>
                            </Tr>)}</Tbody>
                        </Table>
                    </Box>
                    <Text fontSize="xs" color="gray.500">{data.disclaimer}</Text>
                </>
            )}
        </VStack>
    )
}
