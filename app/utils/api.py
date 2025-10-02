from flask_pymongo import PyMongo
from app.schemas.common import PagedListRequestSchema, PagedListResponseSchema
from app.utils.bson import oid_to_string
from app.utils.enums import SortOrder

def get_paginated_results_from_collection(
    mongo: PyMongo,
    collection: str,
    pagination_options: PagedListRequestSchema,
    initial_pipeline_steps: list = [],
) -> PagedListResponseSchema:
    page = int(pagination_options.get("page", 1))
    per_page = int(pagination_options.get("per_page", 10))
    sort_by = pagination_options.get("sort_by")
    sort_order: SortOrder = pagination_options.get("sort_order", SortOrder.ASC)

    # Calculate the number of documents to skip
    skip = (page - 1) * per_page
    data_step = list()
    if sort_by:
        data_step.append({"$sort": {sort_by: sort_order.value}})
    data_step.append({"$skip": skip})
    data_step.append({"$limit": per_page})
    # Aggregation pipeline
    pipeline = [
        *initial_pipeline_steps,
        {"$match": {"_deleted": {"$ne": True}}},
        {"$facet": {"totalData": data_step, "totalCount": [{"$count": "count"}]}},
    ]

    # Execute the aggregation pipeline
    results = list(mongo.db.get_collection(collection).aggregate(pipeline))

    # Extract data from results
    items = oid_to_string(results[0]["totalData"]) if results else []
    total_count = (
        results[0]["totalCount"][0]["count"]
        if results and results[0]["totalCount"]
        else 0
    )
    total_pages = (total_count + per_page - 1) // per_page

    # Prepare the response
    response = {
        "items": items,
        "total_items": total_count,
        "total_pages": total_pages,
        "current_page": page,
        "per_page": per_page,
    }

    return response
