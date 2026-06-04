import arcpy
import os
import json

class Toolbox:
    def __init__(self):
        self.label = "Land Analysis Toolbox"
        self.alias = "land_analysis"
        self.tools = [SummarizeLandParcels]

class SummarizeLandParcels:
    def __init__(self):
        self.label = "Summarize Land Parcels"
        self.description = "Calculates building areas and creates a summary report."

    def getParameterInfo(self):
        layer_parcel = arcpy.Parameter(
            displayName="Input Parcels",
            name="layer_parcel",
            datatype="GPFeatureLayer",
            parameterType="Required",
            direction="Input"
        )
        layer_parcel.filter.list = ["Polygon"]
        
        layer_building = arcpy.Parameter(
            displayName="Input Buildings",
            name="layer_building",
            datatype="GPFeatureLayer",
            parameterType="Required",
            direction="Input"
        )
        layer_building.filter.list = ["Polygon"]
        
        result_table = arcpy.Parameter(
            displayName="Result Table",
            name="result_table",
            datatype="DETable",
            parameterType="Required",
            direction="Output"
        ) 
        
        append_or_overwrite = arcpy.Parameter(
            displayName="Action if Table Exists",
            name="append_or_overwrite",
            datatype="GPString",
            parameterType="Optional",
            direction="Input"
        )
        append_or_overwrite.filter.type = "ValueList"
        append_or_overwrite.filter.list = ["Overwrite", "Append"]
        append_or_overwrite.value = "Overwrite"

        json_file_path = arcpy.Parameter(
            displayName="Output JSON File",
            name="json_file_path",
            datatype="DEFile",
            parameterType="Optional",
            direction="Output"
        )
        json_file_path.filter.list = ["json"]

        return [layer_parcel, layer_building, result_table, append_or_overwrite, json_file_path]

    def updateMessages(self, parameters):
        if parameters[0].value:            
            if arcpy.Describe(parameters[0].value).shapeType != "Polygon":
                parameters[0].setErrorMessage("Must be Polygon")
                
        if parameters[1].value:            
            if arcpy.Describe(parameters[1].value).shapeType != "Polygon":
                parameters[1].setErrorMessage("Must be Polygon")
        return
    
    def updateParameters(self, parameters):
        return
        
    def execute(self, parameters, messages):
        arcpy.AddMessage("Tool is running...")
        
        in_parcel = parameters[0].valueAsText
        in_building = parameters[1].valueAsText
        out_table = parameters[2].valueAsText
        table_action = parameters[3].valueAsText
        out_json = parameters[4].valueAsText
        
        folder_path = os.path.dirname(out_table)
        table_name = os.path.basename(out_table)
        
        if arcpy.Exists(out_table):
            if table_action == "Overwrite":
                arcpy.AddMessage("Removing old data...")
                arcpy.management.DeleteRows(out_table)
        else:
            arcpy.AddMessage("Making new table...")
            if folder_path == "":
                folder_path = arcpy.env.workspace
                
            arcpy.management.CreateTable(folder_path, table_name)
            arcpy.management.AddField(out_table, "Parcel_Name", "TEXT")
            arcpy.management.AddField(out_table, "Inside_Buildings_Code", "TEXT", field_length=1000)
            arcpy.management.AddField(out_table, "Total_Residential_Area", "DOUBLE")
            arcpy.management.AddField(out_table, "Total_Commercial_Area", "DOUBLE")

        arcpy.AddMessage("Loading buildings...")
        bld_list = []
        
        with arcpy.da.SearchCursor(in_building, ["SHAPE@", "code", "primary_use", "SHAPE@AREA"]) as b_cur:
            for row in b_cur:
                bld_list.append(row)

        arcpy.AddMessage("Working on parcels...")
        json_data = []
        
        with arcpy.da.InsertCursor(out_table, ["Parcel_Name", "Inside_Buildings_Code", "Total_Residential_Area", "Total_Commercial_Area"]) as ins_cur:
            with arcpy.da.SearchCursor(in_parcel, ["SHAPE@", "parcel_number"]) as p_cur:
                for row in p_cur:
                    p_shape = row[0]
                    p_id = row[1]
                    
                    codes = []
                    res_total = 0
                    com_total = 0
                    
                    for b in bld_list:
                        b_shape = b[0]
                        b_code = b[1]
                        b_use = b[2]
                        b_area = b[3]
                        
                        if p_shape.contains(b_shape):
                            if b_code != None:
                                codes.append(str(b_code))
                                
                            if b_use == "resd":
                                res_total = res_total + b_area
                            elif b_use == "com":
                                com_total = com_total + b_area
                                
                    codes_txt = ", ".join(codes)
                    
                    ins_cur.insertRow((p_id, codes_txt, res_total, com_total))
                    
                    json_data.append({
                        "Parcel_Name": p_id,
                        "Inside_Buildings_Code": codes_txt,
                        "Total_Residential_Area": res_total,
                        "Total_Commercial_Area": com_total
                    })
                    
        if out_json != None and out_json != "":
            arcpy.AddMessage("Writing JSON file...")
            with open(out_json, "w", encoding="utf-8") as f:
                f.write(json.dumps(json_data, ensure_ascii=False, indent=4))
        
        arcpy.AddMessage("Finished!")
        return