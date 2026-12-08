using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using StructuralEngineering.Analysis;
using StructuralEngineering.Contracts;
using Xunit;

namespace StructuralEngineering.Tests;

public sealed class Wp10Tests
{
    private static readonly JsonObject Fixture = LoadFixture();

    [Fact]
    public void ImportRequestRetainsExplicitScopeAndOptionalEvidence()
    {
        var request = AnalysisSnapshotCodec.ParseImportRequest(
            Fixture["valid_request"]!.ToJsonString());

        Assert.Equal("etabs.beam_snapshot.import/v1", request.OperationSemanticId);
        Assert.Equal(["member-b1"], request.Scope.Members.MemberIds);
        Assert.Equal(["selection-uls"], request.Scope.ResultSelectionIds);
        Assert.Equal(OptionalEvidenceState.Supplied, request.SourceExpectation.ProcessIdentity.State);
        Assert.NotNull(request.SourceExpectation.ModelFileSha256.Value);
    }

    [Fact]
    public void ImportRequestRejectsInvalidShaAndEmptyExplicitScope()
    {
        var invalidSha = Fixture["valid_request"]!.DeepClone().AsObject();
        invalidSha["source_expectation"]!["model_file_sha256"]!["value"] = "bad";
        var emptyExplicit = Fixture["valid_request"]!.DeepClone().AsObject();
        emptyExplicit["scope"]!["members"]!["member_ids"] = new JsonArray();

        Assert.Throws<ArgumentException>(() =>
            AnalysisSnapshotCodec.ParseImportRequest(invalidSha.ToJsonString()));
        Assert.Throws<ArgumentException>(() =>
            AnalysisSnapshotCodec.ParseImportRequest(emptyExplicit.ToJsonString()));
    }

    [Fact]
    public void ValidSnapshotMatchesPythonCanonicalIdentityAndBytes()
    {
        var expected = Fixture["expected"]!.AsObject();
        var result = AnalysisSnapshotCodec.ParseAndValidate(
            Fixture["valid_snapshot"]!.ToJsonString());

        Assert.True(
            result.OperationState == SnapshotOperationState.Completed,
            string.Join(" | ", result.Diagnostics.Select(item => item.Message)));
        Assert.Equal(ExecutionState.Completed, result.Execution);
        Assert.Equal(ApplicabilityState.Applicable, result.Applicability);
        Assert.Equal(EngineeringState.NotEvaluated, result.Engineering);
        Assert.Equal(CompletenessState.CompleteForScope, result.Completeness);
        Assert.Equal(FreshnessState.Current, result.Freshness);
        Assert.Equal(ApprovalState.Unreviewed, result.Approval);
        var snapshot = Assert.IsType<AnalysisSnapshot>(result.Snapshot);
        Assert.Equal(expected["snapshot_id"]!.GetValue<string>(), snapshot.SnapshotId);
        Assert.Equal(expected["raw_capture_id"]!.GetValue<string>(), snapshot.RawCapture.RawCaptureId);

        var canonical = AnalysisSnapshotCodec.CanonicalJsonBytes(snapshot);
        using var streamed = new MemoryStream();
        AnalysisSnapshotCodec.WriteCanonicalJson(streamed, snapshot);
        Assert.Equal(canonical, streamed.ToArray());
        Assert.Equal(expected["canonical_json_byte_count"]!.GetValue<int>(), canonical.Length);
        Assert.Equal(
            expected["canonical_json_sha256"]!.GetValue<string>(),
            Convert.ToHexStringLower(SHA256.HashData(canonical)));
        var replay = Assert.IsType<AnalysisSnapshot>(
            AnalysisSnapshotCodec.ParseAndValidate(
                AnalysisSnapshotCodec.CanonicalJson(snapshot)).Snapshot);
        Assert.Equal(
            AnalysisSnapshotCodec.CanonicalJson(snapshot),
            AnalysisSnapshotCodec.CanonicalJson(replay));
    }

    [Fact]
    public void DuplicateKeysAndNonFiniteNumbersAreRejected()
    {
        var payload = Fixture["valid_snapshot"]!.ToJsonString();
        var invalidPayloads = new[]
        {
            "{\"schema_version\":\"duplicate\"," + payload[1..],
            payload.Replace("\"p\":-12000", "\"p\":NaN", StringComparison.Ordinal)
        };

        foreach (var invalid in invalidPayloads)
        {
            var result = AnalysisSnapshotCodec.ParseAndValidate(invalid);
            Assert.Equal(SnapshotOperationState.PreflightRejected, result.OperationState);
            Assert.Equal(ExecutionState.RejectedInput, result.Execution);
            Assert.Equal("INPUT.SCHEMA", Assert.Single(result.Diagnostics).Code);
        }
    }

    [Theory]
    [InlineData("wp10-vectors.json", "selected", "false")]
    [InlineData("wp10-vectors.json", "name", "\"another combination\"")]
    [InlineData("wp10-normalization-vectors.json", "selected", "false")]
    [InlineData("wp10-normalization-vectors.json", "source_id", "\"combo:another\"")]
    public void PortableReaderRequiresMatchingRawResultSelection(string fixtureName, string field, string valueJson)
    {
        var snapshot = Assert.IsType<AnalysisSnapshot>(AnalysisSnapshotCodec.ParseAndValidate(
            LoadFixture(fixtureName)["valid_snapshot"]!.ToJsonString()).Snapshot);
        var records = snapshot.RawCapture.ModelRecords.Select(record =>
        {
            if (record.RecordKind != RawModelRecordKind.ResultSelection) return record;
            var fields = JsonSerializer.SerializeToNode(record.Fields)!.AsObject();
            var data = fields["data"]?.AsObject() ?? fields;
            data[field] = JsonNode.Parse(valueJson);
            return record with { Fields = fields.Deserialize<Dictionary<string, JsonElement>>()! };
        }).ToArray();
        var raw = snapshot.RawCapture with { ModelRecords = records };
        var rawSha = AnalysisSnapshotCodec.RawCaptureSha256(raw);
        var rawId = $"raw_capture_id:{AnalysisSnapshotCodec.CanonicalizationVersion}:{rawSha}";
        var updated = snapshot with
        {
            RawCapture = raw with { RawCaptureSha256 = rawSha, RawCaptureId = rawId },
            SourceIdentity = snapshot.SourceIdentity with { RawCaptureSha256 = rawSha, RawCaptureId = rawId }
        };
        var snapshotSha = AnalysisSnapshotCodec.SnapshotSha256(updated);
        updated = updated with
        {
            SnapshotSha256 = snapshotSha,
            SnapshotId = $"analysis_snapshot_id:{AnalysisSnapshotCodec.CanonicalizationVersion}:{snapshotSha}"
        };

        var result = AnalysisSnapshotCodec.ParseAndValidate(AnalysisSnapshotCodec.CanonicalJson(updated));
        Assert.Null(result.Snapshot);
        Assert.Equal(SnapshotOperationState.Fenced, result.OperationState);
        Assert.Equal("ETABS.SELECTION_UNPROVED", Assert.Single(result.Diagnostics).Code);
    }

    [Fact]
    public void SnapshotRejectsActionsScaledAgainstDeclaredSourceUnits()
    {
        var snapshot = AnalysisSnapshotCodec.ParseAndValidate(Fixture["valid_snapshot"]!.ToJsonString()).Snapshot!;
        var actionRows = snapshot.ActionRows
            .Select(row => row with { PKn = row.PKn * 1000, V2Kn = row.V2Kn * 1000, V3Kn = row.V3Kn * 1000 })
            .Select(row => row with { RowId = AnalysisSnapshotCodec.ActionRowId(row) })
            .OrderBy(row => row.RowId, StringComparer.Ordinal)
            .ToArray();
        var actionIds = actionRows.ToDictionary(row => row.SourceRowId, row => row.RowId);
        var conversion = snapshot.Units.ConversionToCanonical;
        var invalid = snapshot with
        {
            Units = snapshot.Units with { ConversionToCanonical = conversion with { ForceToKn = conversion.ForceToKn * 1000 } },
            ActionRows = actionRows,
            RowLedger = snapshot.RowLedger with
            {
                Rows = snapshot.RowLedger.Rows.Select(row =>
                    actionIds.TryGetValue(row.SourceRecordId, out var actionId) ? row with { CanonicalId = actionId } : row).ToArray()
            }
        };
        var digest = AnalysisSnapshotCodec.SnapshotSha256(invalid);
        invalid = invalid with
        {
            SnapshotSha256 = digest,
            SnapshotId = $"analysis_snapshot_id:{AnalysisSnapshotCodec.CanonicalizationVersion}:{digest}"
        };

        var result = AnalysisSnapshotCodec.ParseAndValidate(AnalysisSnapshotCodec.CanonicalJson(invalid));
        Assert.Null(result.Snapshot);
        Assert.Equal("UNITS.INVALID", Assert.Single(result.Diagnostics).Code);
    }

    [Theory]
    [InlineData("point", "ETABS.MAPPING_UNRESOLVED")]
    [InlineData("material", "ETABS.MAPPING_UNRESOLVED")]
    [InlineData("section", "ETABS.MAPPING_UNRESOLVED")]
    [InlineData("axis", "ETABS.MAPPING_UNRESOLVED")]
    [InlineData("station", "STATION.UNRESOLVED")]
    [InlineData("ratio", "STATION.UNRESOLVED")]
    [InlineData("cycle", "ETABS.COMBINATION_CYCLE")]
    [InlineData("source-id", "ETABS.ROW_ACCOUNTING")]
    public void PortableReaderBlocksConflictingSourceEvidence(string change, string code)
    {
        var snapshot = AnalysisSnapshotCodec.ParseAndValidate(Fixture["valid_snapshot"]!.ToJsonString()).Snapshot!;
        var invalid = change switch
        {
            "point" => snapshot with { Points = [snapshot.Points[0] with { XMm = 700 }, .. snapshot.Points.Skip(1)] },
            "material" => snapshot with { Materials = [snapshot.Materials[0] with { ElasticModulusNPerMm2 = 12345 }] },
            "section" => snapshot with { Sections = [snapshot.Sections[0] with { WidthMm = 950 }] },
            "axis" => snapshot with { Axes = [snapshot.Axes[0] with { EvidenceReference = snapshot.Materials[0].EvidenceReference }] },
            "station" => snapshot with { Stations = [snapshot.Stations[0] with { PhysicalStationMm = 7000 }] },
            "ratio" => snapshot with { Stations = [snapshot.Stations[0] with { NormalizedRatio = 0.9 }] },
            "cycle" => snapshot with
            {
                LoadCombinations = [snapshot.LoadCombinations[0] with
                {
                    Factors = [new(0, SnapshotResultSelectionKind.LoadCombination, snapshot.LoadCombinations[0].CombinationId, 1)]
                }]
            },
            "source-id" => CollidingSourceId(snapshot),
            _ => throw new ArgumentOutOfRangeException(nameof(change)),
        };
        var digest = AnalysisSnapshotCodec.SnapshotSha256(invalid);
        invalid = invalid with
        {
            SnapshotSha256 = digest,
            SnapshotId = $"analysis_snapshot_id:{AnalysisSnapshotCodec.CanonicalizationVersion}:{digest}",
        };

        var result = AnalysisSnapshotCodec.ParseAndValidate(AnalysisSnapshotCodec.CanonicalJson(invalid));
        Assert.Null(result.Snapshot);
        Assert.Equal(code, Assert.Single(result.Diagnostics).Code);
    }

    private static AnalysisSnapshot CollidingSourceId(AnalysisSnapshot snapshot)
    {
        var row = snapshot.RawCapture.ForceRows[0];
        return snapshot with
        {
            RawCapture = snapshot.RawCapture with
            {
                ForceRows = [row with { SourceRowId = snapshot.Metadata.EvidenceReference }, .. snapshot.RawCapture.ForceRows.Skip(1)],
            },
            RowLedger = snapshot.RowLedger with
            {
                Rows = snapshot.RowLedger.Rows.Where(item => item.SourceRecordId != row.SourceRowId).ToArray(),
                SourceRowCount = snapshot.RowLedger.SourceRowCount - 1,
                AcceptedCount = snapshot.RowLedger.AcceptedCount - 1,
            },
        };
    }

    [Fact]
    public void CompressedTransportRetainsIdentityAndRejectsMalformedEvidence()
    {
        var snapshot = AnalysisSnapshotCodec.ParseAndValidate(Fixture["valid_snapshot"]!.ToJsonString()).Snapshot!;
        using var encoded = new MemoryStream();
        AnalysisSnapshotTransport.Write(encoded, snapshot);
        var bytes = encoded.ToArray();
        Assert.True(AnalysisSnapshotTransport.IsCompressed(bytes));
        encoded.Position = 0;
        var replay = AnalysisSnapshotTransport.Read(encoded);
        Assert.NotNull(replay.Snapshot);
        Assert.Equal(AnalysisSnapshotCodec.CanonicalJsonBytes(snapshot), AnalysisSnapshotCodec.CanonicalJsonBytes(replay.Snapshot!));

        var invalidJson = "{\"schema_version\":\"duplicate\"," + AnalysisSnapshotCodec.CanonicalJson(snapshot)[1..];
        using var duplicate = Compressed(System.Text.Encoding.UTF8.GetBytes(invalidJson));
        Assert.Equal("INPUT.SCHEMA", Assert.Single(AnalysisSnapshotTransport.Read(duplicate).Diagnostics).Code);

        var corrupted = (byte[])bytes.Clone(); corrupted[^8] ^= 1; // gzip CRC32
        using var badChecksum = new MemoryStream(corrupted);
        Assert.Null(AnalysisSnapshotTransport.Read(badChecksum).Snapshot);
        using var truncated = new MemoryStream(bytes[..^5]);
        Assert.Null(AnalysisSnapshotTransport.Read(truncated).Snapshot);
        bytes[0] ^= 1;
        using var badHeader = new MemoryStream(bytes);
        Assert.Throws<InvalidDataException>(() => AnalysisSnapshotTransport.Read(badHeader));

        static MemoryStream Compressed(byte[] json)
        {
            var stream = new MemoryStream(); stream.Write("STRUCTSNAP-GZIP-1\n"u8);
            using (var gzip = new System.IO.Compression.GZipStream(stream, System.IO.Compression.CompressionLevel.Fastest, leaveOpen: true)) gzip.Write(json);
            stream.Position = 0; return stream;
        }
    }

    [Fact]
    public void CanonicalJsonNormalizesNegativeZeroAndPreservesUnicode()
    {
        var value = new Dictionary<string, object>
        {
            ["control"] = "\"\\\b\f\n\r\t\u0001",
            ["negative_zero"] = -0.0,
            ["model"] = "Bâtiment मराठी\u2028\u2029"
        };

        Assert.Equal(
            "{\"control\":\"\\\"\\\\\\b\\f\\n\\r\\t\\u0001\",\"model\":\"Bâtiment मराठी\u2028\u2029\",\"negative_zero\":0}",
            System.Text.Encoding.UTF8.GetString(
                AnalysisSnapshotCodec.CanonicalJsonBytes(value)));
    }

    public static TheoryData<string, string, string, string> InvalidVectors()
    {
        var data = new TheoryData<string, string, string, string>();
        foreach (var item in Fixture["invalid_vectors"]!.AsArray())
        {
            var vector = item!.AsObject();
            var expected = vector["expected"]!.AsObject();
            data.Add(
                vector.ToJsonString(),
                expected["operation_state"]!.GetValue<string>(),
                expected["execution"]!.GetValue<string>(),
                expected["diagnostic"]!.GetValue<string>());
        }
        return data;
    }

    [Theory]
    [MemberData(nameof(InvalidVectors))]
    public void InvalidSnapshotVectorsFailClosed(
        string vectorJson,
        string expectedOperationState,
        string expectedExecution,
        string expectedDiagnostic)
    {
        var snapshot = Fixture["valid_snapshot"]!.DeepClone().AsObject();
        var vector = JsonNode.Parse(vectorJson)!.AsObject();
        foreach (var mutation in vector["mutations"]!.AsArray())
            Mutate(snapshot, mutation!.AsObject());

        var result = AnalysisSnapshotCodec.ParseAndValidate(snapshot.ToJsonString());

        Assert.Null(result.Snapshot);
        Assert.Equal(expectedOperationState, Snake(result.OperationState));
        Assert.Equal(expectedExecution, Snake(result.Execution));
        Assert.Equal(expectedDiagnostic, Assert.Single(result.Diagnostics).Code);
    }

    [Fact]
    public void PortableAssembliesDoNotReferenceEtabsOrOfficeHosts()
    {
        var references = typeof(AnalysisSnapshotCodec).Assembly
            .GetReferencedAssemblies()
            .Select(item => item.Name ?? string.Empty)
            .ToArray();

        Assert.DoesNotContain(references, name =>
            name.Contains("ETABS", StringComparison.OrdinalIgnoreCase) ||
            name.Contains("SAP2000", StringComparison.OrdinalIgnoreCase) ||
            name.Contains("Office", StringComparison.OrdinalIgnoreCase) ||
            name.Contains("Excel", StringComparison.OrdinalIgnoreCase));
    }

    private static void Mutate(JsonObject root, JsonObject mutation)
    {
        var parts = mutation["path"]!.GetValue<string>()
            .TrimStart('/')
            .Split('/');
        JsonNode target = root;
        foreach (var part in parts[..^1])
            target = target is JsonArray array
                ? array[int.Parse(part)]!
                : target[part]!;
        var leaf = parts[^1];
        if (mutation["operation"]!.GetValue<string>() == "remove")
        {
            if (target is JsonArray array) array.RemoveAt(int.Parse(leaf));
            else target.AsObject().Remove(leaf);
            return;
        }

        var replacement = mutation["value"]?.DeepClone();
        if (target is JsonArray targetArray) targetArray[int.Parse(leaf)] = replacement;
        else target.AsObject()[leaf] = replacement;
    }

    private static string Snake<T>(T value) where T : struct, Enum =>
        JsonSerializer.Serialize(value, new JsonSerializerOptions
        {
            Converters = { new System.Text.Json.Serialization.JsonStringEnumConverter(JsonNamingPolicy.SnakeCaseLower) }
        }).Trim('"');

    private static JsonObject LoadFixture(string fileName = "wp10-vectors.json")
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null)
        {
            var path = Path.Combine(
                directory.FullName,
                "contracts",
                "structural-engineering",
                "conformance",
                fileName);
            if (File.Exists(path))
                return JsonNode.Parse(File.ReadAllText(path))!.AsObject();
            directory = directory.Parent;
        }
        throw new FileNotFoundException("WP10 conformance fixture was not found.");
    }
}
